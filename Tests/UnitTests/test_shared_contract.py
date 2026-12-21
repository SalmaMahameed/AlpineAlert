"""Contract tests: no network, AWS credentials or cloud deployment."""
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
import test_uca
from test_uca import core, handler, reports
from Resorts import shared_catalog

ROOT = Path(__file__).resolve().parents[2]

class CfnLoader(yaml.SafeLoader):
    pass

def intrinsic(loader, tag, node):
    if isinstance(node, yaml.ScalarNode):
        return {tag: loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return {tag: loader.construct_sequence(node)}
    return {tag: loader.construct_mapping(node)}

CfnLoader.add_multi_constructor("!", intrinsic)

class IntegrationContractTests(unittest.TestCase):
    def test_feature_ids_unique(self):
        text = (ROOT/"Documentation/UseCases/FeatureRegistry.md").read_text()
        ids = re.findall(r"^\| (F-\d+\.\d+) \|", text, re.M)
        self.assertEqual(set(ids), {f"F-{i}.{j}" for i,n in enumerate([25,16,26],1) for j in range(1,n+1)})
        self.assertEqual(len(ids),67)

    def test_template_matches_table_contract(self):
        keys = json.loads((ROOT/"Documentation/Integration/TableKeys.json").read_text())
        template = yaml.load((ROOT/"Infrastructure/uca-template.yaml").read_text(), Loader=CfnLoader)
        tables = {id.removesuffix("Table"): v["Properties"] for id,v in template["Resources"].items() if v["Type"]=="AWS::DynamoDB::Table"}
        self.assertEqual(len(tables),13)
        self.assertEqual(set(tables),set(keys))
        for name, spec in keys.items():
            actual=tables[name]
            attrs={a["AttributeName"]: a["AttributeType"] for a in actual["AttributeDefinitions"]}
            def compare(schema, pk, sk):
                self.assertEqual(schema[0], {"AttributeName":pk["name"],"KeyType":"HASH"})
                self.assertEqual(attrs[pk["name"]],pk["type"])
                self.assertEqual(len(schema),2 if sk else 1)
                if sk:
                    self.assertEqual(schema[1],{"AttributeName":sk["name"],"KeyType":"RANGE"})
                    self.assertEqual(attrs[sk["name"]],sk["type"])
            compare(actual["KeySchema"],spec["partition_key"],spec["sort_key"])
            gsis=actual.get("GlobalSecondaryIndexes",[])
            self.assertEqual({g["IndexName"] for g in gsis},{g["name"] for g in spec["indexes"]})
            for g in spec["indexes"]:
                compare(next(a["KeySchema"] for a in gsis if a["IndexName"]==g["name"]),g["partition_key"],g["sort_key"])
            self.assertEqual(actual.get("StreamSpecification",{}).get("StreamViewType"),spec["stream"])
            self.assertIn(name+"TableName",template["Outputs"])

    def test_api_contract_matches_implemented_routes(self):
        api=json.loads((ROOT/"Documentation/API/AlpineAlert.openapi.json").read_text())
        template=yaml.load((ROOT/"Infrastructure/uca-template.yaml").read_text(), Loader=CfnLoader)
        live={(e["Properties"]["Method"],e["Properties"]["Path"]) for e in template["Resources"]["UcaFunction"]["Properties"]["Events"].values()}
        planned={(m.upper(),p) for p,ops in api["paths"].items() for m,o in ops.items() if o["x-implementation-status"]=="implemented-source-not-deployed"}
        self.assertEqual(planned,live)
        self.assertEqual(len(live),16)
        self.assertEqual(len([o for v in api["paths"].values() for o in v.values()]),39)
        for path,ops in api["paths"].items():
            for operation in ops.values():
                self.assertTrue(operation["x-feature-ids"])
                self.assertIn("401",operation["responses"])

    def test_canonical_report_and_queue(self):
        with patch.object(reports,"get_resort",return_value={"resort_id":"demo-resort-a","name":"Demo A"}):
            payload={"resort_id":"demo-resort-a","category":"crowd","title":"Queue","description":"Synthetic","queue_minutes":12}
            fields=reports.fields({"user_id":"a"},payload)
            self.assertEqual(fields["resort_id"],"demo-resort-a")
            self.assertEqual(fields["resort_name"],"Demo A")
            self.assertEqual(fields["queue_minutes"],12)
            for q in (-1,601,12.5,True,"12"):
                with self.assertRaises(core.ApiError):
                    reports.fields({"user_id":"a"},{**payload,"queue_minutes":q})
            with self.assertRaises(core.ApiError):
                reports.fields({"user_id":"a"},{**payload,"category":"snow"})

    def test_unknown_resort(self):
        with patch.object(shared_catalog.resorts,"get_item",return_value={}):
            with self.assertRaises(core.ApiError) as e:
                shared_catalog.get_resort("unknown")
            self.assertEqual(e.exception.status,404)
        for invalid in ("Val Thorens","../../x",None):
            with self.assertRaises(core.ApiError):
                shared_catalog.validate_resort_id(invalid)

    def test_catalog_route(self):
        with patch.object(handler,"actor_from",return_value={"user_id":"a","role":"user"}),patch.object(handler,"list_catalog",return_value=[{"resort_id":"demo-resort-a","name":"Demo A"}]):
            out=handler.lambda_handler({"routeKey":"GET /resorts"},None)
            self.assertEqual(out["statusCode"],200)
            self.assertEqual(json.loads(out["body"])["items"][0]["resort_id"],"demo-resort-a")

    def test_resort_report_filter_passed(self):
        with patch.object(handler,"actor_from",return_value={"user_id":"a","role":"user"}),patch.object(handler,"list_reports",return_value=[]) as list_reports:
            out=handler.lambda_handler({"routeKey":"GET /reports","queryStringParameters":{"resort_id":"demo-resort-a"}},None)
            self.assertEqual(out["statusCode"],200)
            list_reports.assert_called_once_with(resort_id="demo-resort-a")

    def test_rankable_queue_excludes_flagged_removed_and_expired(self):
        raw={"report_id":"r","resort_id":"demo-resort-a","status":"published","category":"crowd","queue_minutes":12,"created_at":core.now()-10,"expires_at":core.now()+10,"flags":0}
        candidates=[{"report_id":i} for i in ["r","flagged","removed","expired","other"]]
        rows=[raw,{**raw,"report_id":"flagged","flags":1},{**raw,"report_id":"removed","status":"removed"},{**raw,"report_id":"expired","expires_at":core.now()-1},{**raw,"report_id":"other","resort_id":"demo-resort-b"}]
        with patch.object(reports,"query_resort_reports",return_value=candidates),patch.object(reports.reports,"get_item",side_effect=[{"Item":row} for row in rows]):
            self.assertEqual(reports.rankable_queue_reports("demo-resort-a"),[{"report_id":"r","created_at":raw["created_at"],"queue_minutes":12}])

    def test_profile_name_preserved_by_auth(self):
        user={"user_id":"user-1","role":"user","name":"Edited name","status":"active"}
        event=test_uca.UcaTests().event("GET /users/me")
        with patch.object(core.users,"get_item",return_value={"Item":user}),patch.object(core.users,"update_item",return_value={"Attributes":user}) as update:
            self.assertEqual(core.actor_from(event)["name"],"Edited name")
            self.assertIn("if_not_exists(#n, :name)",update.call_args.kwargs["UpdateExpression"])
