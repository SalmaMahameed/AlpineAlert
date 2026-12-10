# AlpineAlert — shared UI design system

## Design direction
Alpine Modern: English interface, snowy mountain imagery, navy navigation, teal actions, light backgrounds, white cards and clear weather information. All three modules share the same design tokens and components.

## Colors and fonts
See ClientSide/CSS/variables.css for the agreed palette, status colors, typography, radii, borders and layout sizes. Headings: Poppins; body and data: Inter. Fonts load from Google Fonts when internet access is available, with local system fallbacks.

## Shared files
Load CSS in this order: variables.css, global.css, layout.css, components.css, responsive.css. Public pages use site-header/site-nav; authenticated pages use app-shell/sidebar/app-header. Use .btn, .card, .field, .resort-card, .alert and .data-table rather than duplicating styles. Mobile sidebar behavior is provided by JS/layout.js. Use logo.svg on light surfaces and logo-light.svg on dark navigation.

## Review the prototype
Open ClientSide/HTML/design-preview.html locally in a browser, then follow Dashboard preview. The two pages contain illustrative data and original SVG placeholders, not working ski, login, or AWS functionality. Replace resort placeholders with properly licensed photos after the team agrees on resorts.

## Team conventions
- Keep shared styles consistent; coordinate changes through pull requests.
- Use semantic HTML and accessible labels, focus states and responsive layouts.
- All status messages should use text as well as color.
- Agree on the final UI flows and numbered use cases before implementing features.
- API and authentication helpers (api.js and auth.js) are intentionally deferred until the team agrees on API contracts and Cognito configuration.
- Never place AWS credentials, passwords or private data in client files or this public repository.
- The previews are design references, not the final UI planning deliverable. Complete all planned screens and transitions before feature development.
