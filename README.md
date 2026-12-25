# wishdeck
Vibecoded wishlist system

## Settings

WishDeck is configured through environment variables. Backend settings are
read on startup; most can also be overridden at runtime from the **Settings**
page (stored in the database with environment variables as defaults).

### Backend

| Variable | Description | Notes |
| --- | --- | --- |
| `DATABASE_URL` | Full DB connection string | With cnpg, mount the cluster secret and set this to `secretKeyRef name=<cluster> key=uri`. Bare `postgresql://` is rewritten to the async `psycopg` driver automatically. |
| `SECRET_KEY` | JWT signing key | **Required.** Use a long random value (e.g. `openssl rand -hex 32`). |
| `ALGORITHM` | JWT algorithm | Default `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Session lifetime | Default `2880` (48h). |
| `CORS_ORIGINS` | Allowed CORS origins | Comma-separated. Empty in single-ingress deployments (same-origin cookie auth). |
| `BASE_URL` | Public base URL | Used to build default OIDC redirect URIs. |
| `ENABLE_REGISTRATION` | Allow local signup | `true`/`false`. First user is always admin. |
| `REGISTRATION_NOTIFY_URL` | Push message to the admin when someone creates an account | Address of an [ntfy](https://ntfy.sh) topic, e.g. `https://ntfy.sh/<long-secret-name>`. Install the ntfy app and subscribe to the same topic. The message contains the person's name. Anyone who knows the topic can read it, so pick a name that is hard to guess. Empty = off. |
| `NOTIFY_ADMINS_BY_EMAIL` | Email all admins when someone creates an account | `true` (default). Only does something when email is set up. |
| `RESEND_API_KEY` | Sends email through [Resend](https://resend.com): new accounts to the admins, and password resets | Create a key with sending access under [API keys](https://resend.com/api-keys). Empty = off. Password reset also needs `BASE_URL` to be the site's address. |
| `EMAIL_FROM` | Sender address | With Resend: an address on a [domain you verified](https://resend.com/domains), e.g. `WishDeck <wishdeck@example.com>`. If empty, emails only reach the address of your own Resend account. With a mail server: defaults to `SMTP_USERNAME`. |
| `SMTP_HOST` | Mail server to use instead of Resend | Ignored when `RESEND_API_KEY` is set. |
| `SMTP_PORT` | Mail server port | Default `587`. |
| `SMTP_SECURITY` | Mail server encryption | `starttls` (default), `tls` or `none`. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Mail server login | Leave empty if the server needs no login. |
| `ALLOWED_EMAIL_DOMAINS` | Restrict local signup | Comma-separated domains; empty = open. |
| `OIDC_ENABLED` | Enable SSO login | `true`/`false`. |
| `OIDC_NAME` | Button label for the SSO button | e.g. `Microsoft` or `Entra ID`. |
| `OIDC_ISSUER_URL` | Provider Issuer (base URL) | e.g. `https://login.microsoftonline.com/<TENANT>/v2.0`. The discovery document is fetched from `<issuer>/.well-known/openid-configuration`. |
| `OIDC_CLIENT_ID` | OIDC client/application ID | Registered in your IdP. |
| `OIDC_CLIENT_SECRET` | OIDC client secret | Only needed for secret-based token exchange. |
| `OIDC_SCOPES` | Requested scopes | Default `openid email profile`. |
| `OIDC_REDIRECT_URI` | Explicit redirect URI | Usually left empty; defaults to `<BASE_URL>/api/v1/auth/oidc/callback`. |
| `OIDC_AUTO_CREATE_USERS` | JIT-provision IdP users | `true` (default) auto-creates accounts on first login. |
| `OIDC_DEFAULT_ROLE` | Role for new OIDC users | `user` (default) or `admin`. |

### Frontend (OIDC)

The frontend reads its OIDC configuration from `GET /api/v1/auth/oidc/config`
at startup, so the **backend** `OIDC_*` variables are the single source of
truth. The frontend:

- Builds the login redirect from the provider's **discovery document**
  (works with Entra ID, Keycloak, Google, etc. — no hardcoded paths).
- Uses `window.location.origin + /oidc/callback` as the `redirect_uri`.
  This must be registered as a **reply URL** in your IdP.
- Exchanges the returned `code` at `/api/v1/auth/oidc/callback` and stores the
  session cookie.

### Example: Microsoft Entra ID

1. Register an app in Entra ID (App registrations).
2. Add a **Web** platform redirect URI:
   `https://<your-domain>/oidc/callback`
3. Create a client secret.
4. Set backend env vars:

   ```
   OIDC_ENABLED=true
   OIDC_NAME=Microsoft
   OIDC_ISSUER_URL=https://login.microsoftonline.com/<TENANT-ID>/v2.0
   OIDC_CLIENT_ID=<APPLICATION-CLIENT-ID>
   OIDC_CLIENT_SECRET=<CLIENT-SECRET>
   OIDC_SCOPES=openid email profile
   ```

5. Restart the backend; the login page shows the SSO button.

## Mobile add-from-share

WishDeck can receive links from other apps via the Web Share Target API.

### Android

1. Install the PWA: open WishDeck in Chrome → **Add to Home screen**.
2. In any app (e.g. Chrome, YouTube, Twitter), tap **Share** and choose **WishDeck**.
3. WishDeck opens on the `/add` page with the URL and title pre-filled.
4. Pick a wishlist and tap **Save**.

This requires a browser that supports the Web Share Target API (Chrome on Android
and most Chromium-based Android browsers). It is not available on iOS Safari.

### iOS / fallback

On iOS, create a bookmarklet:

1. Copy the snippet below and replace `https://wishdeck.example.com` with your
   WishDeck host:

   ```javascript
   javascript:(function(){const url=encodeURIComponent(location.href);const title=encodeURIComponent(document.title);window.open('https://wishdeck.example.com/add?url='+url+'&title='+title,'_blank');})();
   ```

2. Add any page to your Safari bookmarks, then edit the bookmark and paste the
   snippet above into the URL/address field.
3. Tap the bookmarklet on a product page to open `/add` pre-filled.

### Browser extension

For desktop Chrome/Edge, see [`browser-extension/README.md`](browser-extension/README.md).

## Local development

Use the bundled `docker-compose.yml` (frontend + backend + Postgres). Copy
`.env.example` if present and adjust `SECRET_KEY` and `DATABASE_URL`.
