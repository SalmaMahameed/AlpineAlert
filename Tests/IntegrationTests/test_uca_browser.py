"""UCA browser regression tests. Playwright intercepts every request before it leaves Chromium."""
import json
import os
from pathlib import Path
import time
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://alpinealert.test"
HTML = ORIGIN + "/ClientSide/HTML/"
TOKEN = "alpinealert.uca.idToken"
# A minimal second module exercises shared sign-in without requiring another branch.
DASHBOARD = """
<body>
  <p id="auth-loading">Loading</p>
  <main id="protected-content" hidden data-admin="false">
    <span id="account-name"></span><a id="admin-nav" hidden>Admin</a>
    <button id="logout">Logout</button>
    <a href="community.html">Community</a>
    <p id="message" hidden></p><output id="count"></output>
  </main>
  <script src="../JS/uca-config.js"></script>
  <script src="../JS/uca-api.js"></script>
  <script src="../JS/uca-session.js"></script>
  <script>
    alpineReady.then(async () => {
      try {
        const data = await AlpineAlert.request("/dashboard", {method: "GET"});
        document.getElementById("count").textContent = data.favorite_count;
      } catch (error) { AlpineAlert.message(error.message); }
    });
  </script>
</body>
"""
PAGES = {
    "home": ".uca-hero", "login": "#login-form", "register": "#register-form",
    "community": "#reports article", "create-report": "#report-form",
    "admin-dashboard": "#stats article", "manage-reports": "#admin-reports td[data-label]",
    "manage-users": "#admin-users td[data-label]",
}


def fixture(name):
    return json.loads((ROOT / "Data" / name).read_text(encoding="utf-8"))


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.users = fixture("UCA/Users.json")
        self.reports = fixture("UCA/Reports.json")
        self.resorts = fixture("Shared/Resorts.json")
        self.actor = self.users[0]
        now = int(time.time())
        for i, report in enumerate(self.reports):
            report.update(created_at=now - 60 * i, expires_at=now + 3600, expired=False, status="published")
        self.reports[1]["title"] = "Queue at the main lift"
        self.calls = []
        self.errors = []
        self.failures = {}
        self.configured = True
        self.landing = "community.html"
        self.enabled_pages = []
        self.dashboard = DASHBOARD
        self.context = self.browser.new_context(service_workers="block")
        self.addCleanup(self.context.close)
        self.context.route("**/*", self.respond)
        self.page = self.context.new_page()
        self.page.set_default_timeout(4000)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("dialog", lambda dialog: dialog.accept())
        self.find = self.page.locator

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def respond(self, route):
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if url.hostname in ("fonts.googleapis.com", "fonts.gstatic.com"):
            return route.fulfill(body="", content_type="text/css")
        if url.hostname == "cognito-idp.us-east-1.amazonaws.com":
            headers = {"Access-Control-Allow-Origin": ORIGIN, "Access-Control-Allow-Headers": "*",
                       "Access-Control-Allow-Methods": "POST,OPTIONS"}
            if request.method == "OPTIONS":
                return route.fulfill(headers=headers, body="")
            operation = request.headers["x-amz-target"].split(".")[-1]
            self.calls.append(operation)
            result = {"AuthenticationResult": {"IdToken": "fixture"}} if operation == "InitiateAuth" else {}
            return route.fulfill(headers=headers, json=result)
        if url.hostname == "alpinealert.test" and path.startswith("/ClientSide/"):
            if request.url == HTML + "dashboard.html" and self.landing == "dashboard.html":
                return route.fulfill(body=self.dashboard, content_type="text/html")
            if path.removeprefix("/ClientSide/HTML/") in self.enabled_pages:
                return route.fulfill(body="<h1>Team page fixture</h1>", content_type="text/html")
            file = (ROOT / path.lstrip("/")).resolve()
            if file.is_relative_to(ROOT / "ClientSide") and file.is_file():
                if file.name == "uca-config.js":
                    # Never use a developer's local AWS identifiers during the tests.
                    config = file.read_text(encoding="utf-8")
                    settings = {"clientId": "", "userPoolId": "", "apiBaseUrl": "", "region": "us-east-1",
                                "userLandingPage": self.landing, "enabledPages": self.enabled_pages}
                    if self.configured:
                        settings.update(clientId="fixture", userPoolId="fixture", apiBaseUrl="/api")
                    config += "\nObject.assign(AlpineConfig, " + json.dumps(settings) + ");"
                    return route.fulfill(body=config, content_type="application/javascript")
                return route.fulfill(path=file)
        if request.url == ORIGIN + "/upload" and request.method == "POST":
            self.calls.append("upload")
            return route.fulfill(status=204)
        if request.url.startswith(ORIGIN + "/api/"):
            if request.headers.get("authorization") != "Bearer fixture":
                self.errors.append("Expected a test session")
            endpoint = path[4:]
            body = request.post_data_json if request.post_data else {}
            self.calls.append((request.method, endpoint, body))
            if endpoint in self.failures:
                return route.fulfill(status=self.failures[endpoint], json={"message": "Test request declined."})
            result = self.api(request.method, endpoint, body)
            if result is not None:
                return route.fulfill(json=result)
        self.errors.append("Unexpected request " + request.method + " " + path)
        route.abort()

    def api(self, method, endpoint, body):
        if endpoint == "/dashboard" and method == "GET" and self.landing == "dashboard.html":
            return dict(favorite_count=3, upcoming_trip_count=0, unread_notification_count=1,
                        recommendations=[], weather_warning=None, forecast_days=[])
        if endpoint == "/users/me":
            return self.actor
        if endpoint == "/resorts":
            return {"items": self.resorts}
        if endpoint == "/admin/stats":
            return dict(users=4, blocked=1, published=2, flagged=1, expired=0, removed=0)
        if endpoint == "/admin/users":
            return {"items": self.users}
        if endpoint.startswith("/admin/users/") and method == "PATCH":
            user = next(u for u in self.users if endpoint.endswith("/" + u["user_id"]))
            user.update(status=body["status"])
            return user
        if endpoint == "/admin/reports":
            return {"items": self.reports}
        if endpoint == "/reports/upload" and method == "POST":
            return {"fields": {}, "url": ORIGIN + "/upload", "key": "fixture.png"}
        if endpoint == "/reports":
            if method == "POST":
                return {"report_id": "new", **body}
            return {"items": [r for r in self.reports if r["status"] == "published" and not r["expired"]]}
        for r in self.reports:
            path = "/reports/" + r["report_id"]
            if endpoint == "/admin" + path and method == "PATCH":
                r["flags"] = 0
                if body["action"] == "remove":
                    r["status"] = "removed"
                return r
            if endpoint == path:
                if method == "PATCH":
                    r.update(body)
                if method == "DELETE":
                    r["status"] = "deleted"
                return r
            if endpoint == path + "/vote":
                r[body["vote"] + "_votes"] += 1
                return {}
            if endpoint == path + "/flag":
                r["flags"] += 1
                return {}

    def visit(self, name, query=""):
        self.page.goto(HTML + name + ".html" + query)

    def sign_in(self, admin=False, query=""):
        self.actor = self.users[2] if admin else self.users[0]
        self.visit("login", query)
        self.enter_credentials()

    def enter_credentials(self):
        self.find("#email").fill(self.actor["email"])
        self.find("#password").fill("Synthetic!7")
        self.submit("login-form")

    def submit(self, form):
        self.find("#" + form + " button[type=submit]").click()

    def test_eight_responsive_layouts(self):
        # F-1.1, F-1.8, F-1.18. Include long unbroken names and user content.
        self.reports[0]["title"] = "Z" * 120
        self.reports[0]["description"] = "Q" * 2000
        self.users[2]["name"] = "N" * 100
        self.actor = self.users[2]
        self.visit("home")
        self.page.evaluate("key => sessionStorage.setItem(key, 'fixture')", TOKEN)
        for width in (1440, 1200, 768, 390, 320):
            self.page.set_viewport_size({"width": width, "height": 900})
            for name, selector in PAGES.items():
                with self.subTest(width=width, page=name):
                    self.visit(name)
                    expect(self.find(selector).first).to_be_visible()
                    self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), width)
                    missing = self.page.evaluate("""() => Array.from(document.links).filter(a =>
                        a.hash && !document.getElementById(a.hash.slice(1))).map(a => a.href)""")
                    self.assertEqual(missing, [])
                    for href in self.find("a").evaluate_all("links=>links.map(a=>a.pathname)"):
                        self.assertTrue((ROOT / href.lstrip("/")).is_file(), href)
                    menu = self.find("[data-menu-toggle]")
                    if menu.count():
                        self.assertEqual(menu.is_visible(), width <= 720)
                        if width <= 720:
                            menu.click()
                            expect(self.find("#app-sidebar")).to_be_visible()
                            self.page.keyboard.press("Escape")
                            expect(self.find("#app-sidebar")).to_be_hidden()

    def test_auth_artwork_and_headers(self):
        # F-1.1, F-1.2, F-1.4. Verify the two-column public layout and its narrow-screen alternative.
        self.page.set_viewport_size({"width": 1200, "height": 900})
        for name in ("home", "login", "register"):
            self.visit(name)
            self.assertAlmostEqual(self.find(".site-header").bounding_box()["height"], 84, delta=0.5)
            if name == "home":
                continue
            expect(self.find("#destination-note")).to_be_hidden()
            expect(self.find('a[href*="admin-dashboard"], [name="role"]')).to_have_count(0)
            art = self.find("img.uca-auth-art")
            expect(art).to_be_visible()
            self.assertGreater(art.evaluate("img => img.naturalWidth"), 0)
            form = self.find(".uca-auth-card").bounding_box()
            self.assertEqual(form["width"], 480)
            self.assertEqual(art.bounding_box()["width"], 600)
            self.assertEqual(art.bounding_box()["x"], form["x"] + form["width"] + 24)
            self.page.set_viewport_size({"width": 919, "height": 900})
            expect(art).to_be_hidden()
            self.page.set_viewport_size({"width": 920, "height": 900})
            expect(art).to_be_visible()
            self.page.set_viewport_size({"width": 1200, "height": 900})
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        self.assertAlmostEqual(self.find(".app-header").bounding_box()["height"], 64, delta=0.5)

    def test_home_actions_keep_intent_and_explain_fallback(self):
        # F-1.1, F-1.4. No link to a missing module in an independent checkout.
        self.visit("home")
        self.find(".uca-hero").get_by_role("link", name="Explore resorts").click()
        expect(self.page).to_have_url(HTML + "login.html?next=explore")
        expect(self.find("#destination-note")).to_contain_text("Community")
        self.find("main a[href$='register.html?next=explore']").click()
        expect(self.find("#destination-note")).to_contain_text("Explore resorts")
        self.find("#login-link a").click()
        expect(self.page).to_have_url(HTML + "login.html?next=explore")
        self.enter_credentials()
        expect(self.find("#reports article")).to_have_count(2)
        expect(self.find("a[href^='resort-details.html']")).to_have_count(0)
        expect(self.find("a[href='explore-resorts.html']")).to_have_count(0)

    def test_home_actions_reach_enabled_team_pages(self):
        self.enabled_pages = ["explore-resorts.html", "trip-planner.html"]
        self.visit("home")
        self.find(".uca-hero").get_by_role("link", name="Explore resorts").click()
        self.enter_credentials()
        expect(self.page).to_have_url(HTML + "explore-resorts.html")
        self.visit("home")
        self.find(".uca-hero").get_by_role("link", name="Plan a trip").click()
        expect(self.page).to_have_url(HTML + "register.html?next=trip")
        self.find("#login-link a").click()
        self.enter_credentials()
        expect(self.page).to_have_url(HTML + "trip-planner.html")

    def test_home_actions_reject_unknown_targets_and_keep_admin_precedence(self):
        self.enabled_pages = ["explore-resorts.html"]
        self.visit("login", "?next=https%3A%2F%2Fexample.invalid")
        expect(self.find("#destination-note")).to_be_hidden()
        self.enter_credentials()
        expect(self.find("#reports article")).to_have_count(2)
        self.sign_in(admin=True, query="?next=explore")
        expect(self.find("#stats article")).to_have_count(6)

    def test_integrated_sidebar_and_resort_details(self):
        # INT-03. Resort identifiers cannot add a second query parameter to the handoff.
        self.enabled_pages = ["explore-resorts.html", "resort-details.html", "my-profile.html"]
        self.reports[0]["resort_id"] = "demo&extra=1"
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        nav = self.find('nav[aria-label="Workspace"] a')
        self.assertEqual(nav.evaluate_all("links => links.map(a => a.getAttribute('href'))"),
                         ["explore-resorts.html", "community.html", "create-report.html", "my-profile.html", "home.html"])
        self.find("#reports article").first.get_by_role("link", name="View resort details").click()
        expect(self.page).to_have_url(HTML + "resort-details.html?resort_id=demo%26extra%3D1")

    def test_signup_verification_and_reset(self):
        # F-1.1–F-1.5
        self.visit("home")
        self.find(".uca-hero").get_by_role("link", name="Plan a trip").click()
        expect(self.find("#destination-note")).to_contain_text("Plan a trip")
        self.find("#name").fill("Skier")
        self.find("#email").fill(self.actor["email"])
        self.find("#password").fill("Synthetic!7")
        self.find("#confirm-password").fill("Mismatch!7")
        self.submit("register-form")
        expect(self.find("#message")).to_contain_text("do not match")
        self.assertNotIn("SignUp", self.calls)
        self.find("#confirm-password").fill("Synthetic!7")
        self.submit("register-form")
        expect(self.find("#verify-email")).to_have_value(self.actor["email"])
        self.find("#resend-code").click()
        expect(self.find("#message")).to_contain_text("new code")
        self.find("#verify-code").fill("000000")
        self.submit("verify-form")
        expect(self.find("h1")).to_have_text("Email verified")
        self.find("#login-link a").click()
        expect(self.page).to_have_url(HTML + "login.html?next=trip")
        self.find("#email").fill(self.actor["email"])
        self.find("#show-reset").click()
        self.submit("request-reset")
        self.find("#reset-code").fill("000000")
        self.find("#new-password").fill("weakpassword")
        self.submit("confirm-reset")
        expect(self.find("#message")).to_contain_text("symbol")
        self.find("#new-password").fill("Synthetic!8")
        self.submit("confirm-reset")
        expect(self.find("#login-form")).to_be_visible()
        self.assertEqual(self.calls, ["SignUp", "ResendConfirmationCode", "ConfirmSignUp",
                                     "ForgotPassword", "ConfirmForgotPassword"])

    def test_guest_user_admin_and_sign_out(self):
        # F-1.4, F-1.6, F-1.7
        self.visit("community")
        expect(self.find("#message a")).to_be_visible()
        self.assertEqual(self.calls, [])
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        expect(self.find("#admin-nav")).to_be_hidden()
        self.visit("manage-users")
        expect(self.find("#message")).to_contain_text("Administrator access")
        self.assertNotIn(("GET", "/admin/users", {}), self.calls)
        self.find("#logout").click()
        self.page.wait_for_url("**/home.html")
        self.assertIsNone(self.page.evaluate("key=>sessionStorage.getItem(key)", TOKEN))
        self.page.go_back()
        expect(self.find("#protected-content")).to_be_hidden()
        expect(self.find("#message a")).to_be_visible()

    def test_failed_account_check_and_expiration(self):
        self.failures["/users/me"] = 403
        self.sign_in()
        expect(self.find("#message")).to_contain_text("declined")
        self.assertIsNone(self.page.evaluate("key=>sessionStorage.getItem(key)", TOKEN))
        self.failures.clear()
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        self.failures["/reports"] = 401
        self.find("#refresh").click()
        expect(self.find("#message")).to_contain_text("expired")
        self.assertIsNone(self.page.evaluate("key=>sessionStorage.getItem(key)", TOKEN))

    def test_unconfigured_checkout(self):
        self.configured = False
        self.sign_in()
        expect(self.find("#message")).to_contain_text("AWS is not configured")
        self.assertEqual(self.calls, [])

    def test_dashboard_handoff_and_admin_precedence(self):
        # INT-01 / F-1.4, F-1.6, F-1.7
        self.landing = "dashboard.html"
        self.sign_in()
        expect(self.find("#count")).to_have_text("3")
        self.assertEqual(self.calls, ["InitiateAuth", ("GET", "/users/me", {}),
                                      ("GET", "/users/me", {}), ("GET", "/dashboard", {})])
        self.find("a[href='community.html']").click()
        expect(self.find("#reports article")).to_have_count(2)
        self.find("a[href='dashboard.html']").click()
        expect(self.find("#count")).to_have_text("3")
        self.assertEqual(self.calls.count("InitiateAuth"), 1)
        self.find("#logout").click()
        self.page.wait_for_url("**/home.html")
        self.assertIsNone(self.page.evaluate("k=>sessionStorage.getItem(k)", TOKEN))
        self.sign_in(admin=True)
        expect(self.find("#stats article")).to_have_count(6)
        self.assertEqual(self.calls.count(("GET", "/dashboard", {})), 2)

    def test_dashboard_guest_and_missing_account_controls(self):
        # F-1.7. The module's alert may be inside hidden content.
        self.landing = "dashboard.html"
        self.visit("dashboard")
        expect(self.page.get_by_role("link", name="Go to login")).to_be_visible()
        expect(self.find("#protected-content")).to_be_hidden()
        self.assertIsNone(self.page.evaluate("window.alpineReady"))
        self.page.evaluate("k=>sessionStorage.setItem(k,'fixture')", TOKEN)
        self.dashboard = DASHBOARD.replace('id="logout"', 'id="missing"')
        self.visit("dashboard")
        expect(self.find("[role=alert]")).to_contain_text("missing required account controls")
        self.assertIsNone(self.page.evaluate("window.alpineReady"))
        expect(self.find("#protected-content")).to_be_hidden()
        self.assertEqual(self.calls, [])

    def test_dashboard_expiry_without_body_marker(self):
        self.landing = "dashboard.html"
        self.failures["/dashboard"] = 401
        self.sign_in()
        self.page.wait_for_url("**/login.html?expired=1")
        expect(self.find("#message")).to_contain_text("expired")
        self.assertIsNone(self.page.evaluate("k=>sessionStorage.getItem(k)", TOKEN))

    def test_account_blocked_during_session(self):
        # INT-02 / F-1.7, F-1.21. A rejected account check ends the current session.
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        expect(self.find("a[href='dashboard.html']")).to_have_count(0)
        self.calls.clear()
        self.failures.update({"/reports": 403, "/users/me": 403})
        self.find("#refresh").click()
        self.page.wait_for_url("**/login.html?inactive=1")
        expect(self.find("#message")).to_contain_text("access was denied")
        self.assertEqual(self.calls, [("GET", "/reports", {}), ("GET", "/users/me", {})])
        self.assertIsNone(self.page.evaluate("k=>sessionStorage.getItem(k)", TOKEN))

    def test_denied_action_keeps_an_active_session(self):
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        path = "/reports/demo-report-01"
        self.calls.clear()
        self.failures[path] = 403
        self.page.get_by_role("button", name="Delete", exact=True).click()
        expect(self.find("#message")).to_contain_text("declined")
        self.assertEqual(self.calls, [("DELETE", path, {}), ("GET", "/users/me", {})])
        self.assertEqual(self.page.evaluate("k=>sessionStorage.getItem(k)", TOKEN), "fixture")
        expect(self.find("#protected-content")).to_be_visible()

    def test_community_filters_and_actions(self):
        # F-1.8, F-1.9, F-1.12–F-1.14
        self.sign_in()
        titles = self.find("#reports h2")
        expect(titles.first).to_have_text(self.reports[0]["title"])
        self.find("#sort-reports").select_option("oldest")
        expect(titles.first).to_have_text(self.reports[1]["title"])
        self.find("#sort-reports").select_option("helpful")
        expect(titles.first).to_have_text(self.reports[0]["title"])
        self.find("#resort-filter").fill("unknown")
        self.find("button:has-text('Clear filter')").click()
        expect(titles).to_have_count(2)
        self.find("#resort-filter").fill("RESORT B")
        expect(titles).to_have_count(1)
        self.page.get_by_role("button", name="Helpful (0)", exact=True).click()
        expect(self.find("#reports")).to_contain_text("100% helpful")
        self.find("button:has-text('Flag report')").click()
        expect(self.find("#message")).to_contain_text("flagged")
        self.assertEqual(self.reports[1]["flags"], 1)
        self.assertIn(("POST", "/reports/demo-report-02/vote", {"vote": "up"}), self.calls)
        self.find("#resort-filter").fill("")
        self.find("#reports a:has-text('Edit')").click()
        expect(self.find("h1")).to_have_text("Edit Report")
        self.find("#title").fill("New title")
        self.submit("report-form")
        expect(titles.first).to_have_text("New title")
        self.find("button:has-text('Delete')").click()
        expect(titles).to_have_count(1)
        self.assertEqual(self.reports[0]["status"], "deleted")

    def test_create_report_queue_and_photo(self):
        # F-1.10, F-1.11. Validate before sending the upload request.
        self.sign_in()
        self.find("#protected-content a[href='create-report.html']").click()
        self.find("#resort_id").select_option("demo-resort-a")
        expect(self.find("#queue_minutes")).to_be_hidden()
        self.find("#category").select_option("crowd")
        self.find("#queue_minutes").fill("601")
        self.assertFalse(self.find("#queue_minutes").evaluate("field => field.checkValidity()"))
        self.find("#queue_minutes").fill("0")
        self.find("#title").fill("Lift")
        self.find("#description").fill("   ")
        self.submit("report-form")
        expect(self.find("#message")).to_contain_text("observation")
        self.find("#description").fill("Open")
        self.find("#photo").set_input_files({"name": "big.png", "mimeType": "image/png",
                                              "buffer": b"x" * (5 * 1024 * 1024 + 1)})
        self.submit("report-form")
        expect(self.find("#message")).to_contain_text("5 MB")
        self.assertFalse(any(c[0] == "POST" for c in self.calls if isinstance(c, tuple)))
        self.find("#photo").set_input_files({"name": "demo.png", "mimeType": "image/png", "buffer": b"fixture"})
        self.submit("report-form")
        self.page.wait_for_url("**/community.html")
        post = ("POST", "/reports", {"resort_id": "demo-resort-a", "title": "Lift", "description": "Open",
                                     "category": "crowd", "queue_minutes": 0, "photo_key": "fixture.png"})
        self.assertLess(self.calls.index("upload"), self.calls.index(post))

    def test_report_prefill_and_ownership(self):
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        self.visit("create-report", "?resort_id=demo-resort-b")
        expect(self.find("#resort_id")).to_have_value("demo-resort-b")
        self.find("#category").select_option("crowd")
        self.find("#queue_minutes").fill("12")
        self.find("#category").select_option("snow")
        expect(self.find("#queue_minutes")).to_be_disabled()
        self.find("#title").fill("Snow")
        self.find("#description").fill("Fresh")
        self.submit("report-form")
        self.page.wait_for_url("**/community.html")
        self.assertIn(("POST", "/reports", {"resort_id": "demo-resort-b", "title": "Snow",
                                             "description": "Fresh", "category": "snow"}), self.calls)
        self.visit("create-report", "?id=demo-report-02")
        expect(self.find("#message")).to_contain_text("own report")
        expect(self.find("#report-form")).to_be_hidden()
        self.resorts = []
        self.visit("create-report")
        expect(self.find("#message")).to_contain_text("No resorts")
        expect(self.find("#report-form")).to_be_hidden()

    def test_moderate_and_filter_reports(self):
        # F-1.18, F-1.23–F-1.25
        self.reports[1]["expired"] = True
        self.sign_in(admin=True)
        expect(self.find("#stats article")).to_have_count(6)
        expect(self.find("#flagged-reports")).to_contain_text(self.reports[0]["title"])
        self.find("a[href$='?status=flagged']").click()
        expect(self.find("#status-filter")).to_have_value("flagged")
        self.find("button:has-text('Dismiss flags')").click()
        expect(self.find("#admin-reports")).to_contain_text("No matching")
        self.find("#status-filter").select_option("expired")
        expect(self.find("#admin-reports")).to_contain_text(self.reports[1]["title"])
        self.find("#resort-filter").select_option("demo-resort-a")
        expect(self.find("#admin-reports")).to_contain_text("No matching")
        self.find("#status-filter").select_option("published")
        self.find("button:has-text('Remove')").click()
        expect(self.find("#admin-reports")).to_contain_text("No matching")
        self.find("#status-filter").select_option("removed")
        expect(self.find("#admin-reports")).to_contain_text(self.reports[0]["title"])

    def test_admin_review_shows_author_and_reported_queue(self):
        # F-1.23. Zero minutes is a valid measurement, unlike a missing queue.
        self.reports[0].update(category="crowd", queue_minutes=0)
        self.reports[1].pop("queue_minutes")
        self.sign_in(admin=True)
        self.find("a[href$='?status=flagged']").click()
        row = self.find("#admin-reports tr").first
        expect(row).to_contain_text(self.reports[0]["author_name"])
        expect(row).to_contain_text("Reported queue: 0 min")
        self.find("#status-filter").select_option("all")
        expect(self.find("#admin-reports tr").nth(1)).not_to_contain_text("Reported queue:")

    def test_community_recovers_after_failed_refresh(self):
        # F-1.8, F-1.9. Keep a failed request distinct from a valid, empty result.
        self.sign_in()
        expect(self.find("#reports article")).to_have_count(2)
        self.find("#resort-filter").fill("Resort B")
        self.failures["/reports"] = 503
        self.find("#refresh").click()
        expect(self.find("#message")).to_contain_text("refreshing")
        expect(self.find("#resort-filter")).to_be_disabled()
        expect(self.find("#sort-reports")).to_be_disabled()
        expect(self.find("#reports")).not_to_contain_text("No reports")
        self.failures.clear()
        self.find("#refresh").click()
        expect(self.find("#resort-filter")).to_be_enabled()
        expect(self.find("#sort-reports")).to_be_enabled()
        expect(self.find("#reports article")).to_have_count(1)
        expect(self.find("#reports")).to_contain_text(self.reports[1]["title"])
        expect(self.find("#message")).to_be_hidden()

    def test_admin_directories_retry_failed_loads(self):
        # F-1.19, F-1.23. Retry only the read, never the previous write.
        self.sign_in(admin=True)
        expect(self.find("#stats article")).to_have_count(6)
        for kind, control in [("users", "#user-filter"), ("reports", "#status-filter")]:
            with self.subTest(directory=kind):
                self.failures["/admin/" + kind] = 503
                self.visit("manage-" + kind)
                table = self.find("#admin-" + kind)
                expect(table).to_contain_text("unavailable")
                expect(self.find(control)).to_be_disabled()
                if kind == "reports":
                    expect(self.find("#resort-filter")).to_be_disabled()
                self.failures.clear()
                table.get_by_role("button", name="Try again").click()
                expect(self.find(control)).to_be_enabled()
                expect(table.locator("td[data-label]").first).to_be_visible()
                expect(self.find("#message")).to_be_hidden()
                self.assertEqual(self.calls[-1], ("GET", "/admin/" + kind, {}))

    def test_retry_preserves_filter_without_repeating_user_change(self):
        # F-1.20, F-1.21. A successful block can be followed by a failed list refresh.
        self.sign_in(admin=True)
        self.find("#protected-content a[href='manage-users.html']").click()
        self.find("#user-filter").fill("SKIER-A")
        self.failures["/admin/users"] = 503
        self.page.get_by_role("button", name="Block", exact=True).click()
        expect(self.find("#admin-users")).to_contain_text("unavailable")
        self.failures.clear()
        self.page.get_by_role("button", name="Try again").click()
        expect(self.find("#user-filter")).to_have_value("SKIER-A")
        expect(self.find("#admin-users .uca-status")).to_have_text("Blocked")
        self.assertEqual(self.calls.count(("PATCH", "/admin/users/demo-user-01", {"status": "blocked"})), 1)

    def test_user_management(self):
        # F-1.19–F-1.22
        self.sign_in(admin=True)
        self.find("#protected-content a[href='manage-users.html']").click()
        self.find("#user-filter").fill("moderator")
        expect(self.find("#admin-users")).to_contain_text("Protected")
        expect(self.find("#admin-users button")).to_have_count(0)
        self.find("#user-filter").fill("SKIER-A")
        expect(self.find("#admin-users tr")).to_have_count(1)
        self.page.get_by_role("button", name="Block", exact=True).click()
        self.page.get_by_role("button", name="Unblock", exact=True).click()
        expect(self.find("#admin-users .uca-status")).to_have_text("Active")
        self.assertIn(("PATCH", "/admin/users/demo-user-01", {"status": "blocked"}), self.calls)
        self.assertIn(("PATCH", "/admin/users/demo-user-01", {"status": "active"}), self.calls)


if __name__ == "__main__":
    unittest.main()
