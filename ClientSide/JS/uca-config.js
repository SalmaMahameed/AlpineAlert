// Public identifiers only. Fill these from the deployed stack outputs.
window.AlpineConfig = {
    region: "us-east-1",
    userPoolId: "",
    clientId: "",
    apiBaseUrl: "",
    // Set "dashboard.html" only after the page and GET /dashboard are integrated.
    userLandingPage: "community.html",
    // Add only integrated, tested pages, e.g. ["explore-resorts.html", "resort-details.html", "trip-planner.html"].
    enabledPages: []
};

window.AlpineUCAConfig = window.AlpineConfig; // compatibility with existing pages
