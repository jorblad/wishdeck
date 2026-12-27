# WishDeck

Vibecoded wishlist system for families and friends, to host yourself. It runs in
the browser and can be installed as an app on phones and computers.

## Features

- **Wishlists** that are private, unlisted (anyone with the link) or public, with
  categories, priorities, prices and archiving.
- **Add items quickly:** fetch title, price and image from a link, import many
  items at once, share from other apps on Android, or use the browser extension.
- **Share the work:** give others access to view, edit or manage a list.
- **Claims:** others can reserve an item or mark it as bought, with or without an
  account. When signed in, the person the list is for does not see the claims.
- **Gift exchange** (optional): draw who gives to whom. People in the same family
  are never paired, and the organizer decides if members see the whole draw.
- **Accounts:** email and password, single sign-on (OIDC), or both. Admins can be
  notified when someone creates an account, and passwords can be reset by email.
- English and Swedish, light and dark theme.

## Run with Docker

You need Docker with the Compose plugin.

1. Get the code and create the settings file:

   ```bash
   git clone https://github.com/jorblad/wishdeck.git
   cd wishdeck
   cp .env.example .env
   ```

2. Edit `.env`. Set `SECRET_KEY` to a long random value (`openssl rand -hex 32`)
   and `BASE_URL` to the address people will use.
3. Start it:

   ```bash
   docker compose -f docker-compose.yml up -d --build
   ```

   Keep `-f docker-compose.yml`. Without it, Compose also reads
   `docker-compose.override.yml` and starts the development setup.

4. Open <http://localhost:8080> (change the port with `HTTP_PORT`) and create an
   account. The first account becomes the admin.

Put a reverse proxy with HTTPS in front of it for real use. The login cookie is
only sent over HTTPS unless you set `COOKIE_SECURE=false`, and installing the app
and browser notifications need HTTPS too.

Everything is stored in an SQLite database in the `db-data` volume, so back that
up. To use PostgreSQL instead, change `DATABASE_URL` in `docker-compose.yml`.
Database migrations run when the backend starts, so upgrading only takes new code
or images.

Each release also publishes ready-made images for amd64 and arm64:
`ghcr.io/jorblad/wishdeck/backend` and `ghcr.io/jorblad/wishdeck/frontend`, tagged
with the version (such as `1.8.0`) and `latest`. The frontend image expects to
reach the backend at `http://backend:8000`.

## Settings

Admins can change most settings on the **Settings** page. The same settings can be
given as environment variables, which are read when the backend starts. **An
environment variable always wins:** the setting is then locked on the Settings
page, even if the variable is empty.

`docker-compose.yml` sets the variables listed in its `environment` section, with
values from `.env`, so those are locked on the Settings page. Variables that are
not listed there, such as those for email, have no effect in `.env`. Change them on
the Settings page, or add them to `docker-compose.yml`.

To stop people from creating accounts with a password once everyone has joined, turn
off **Allow local registration** on
the Settings page. With `docker-compose.yml`, set `ENABLE_REGISTRATION=false` in
`.env` instead and run `docker compose -f docker-compose.yml up -d`.

### Backend

Variables marked with * can only be set as environment variables.

| Variable | Description | Notes |
| --- | --- | --- |
| `DATABASE_URL` * | Full DB connection string | Default is an SQLite file, `./data/wishdeck.db`. With cnpg, mount the cluster secret and set this to `secretKeyRef name=<cluster> key=uri`. Bare `postgresql://` is rewritten to the async `psycopg` driver automatically. |
| `SECRET_KEY` * | JWT signing key | Use a long random value (e.g. `openssl rand -hex 32`). If you leave the example value, the app generates its own key and keeps it in the database. |
| `JWT_ALGORITHM` * | JWT algorithm | Default `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` * | How long a login lasts without being used | Default `10080` (7 days). A login in use is renewed daily. |
| `COOKIE_SECURE` * | Only send the login cookie over HTTPS | `true` (default). Set `false` only if the site runs without HTTPS. |
| `CORS_ORIGINS` * | Allowed CORS origins | Comma-separated. Defaults to local development addresses. Not needed when the site and the API share one address, as with the bundled frontend. |
| `ENVIRONMENT` * | `production` (default) or `development` | |
| `LOG_LEVEL` * | Backend log level | Default `INFO`. |
| `BASE_URL` | Public base URL | Used for links in emails. Password reset by email needs it to be the site's real address. |
| `APP_NAME` | Name shown in the header and the browser tab | Default `WishDeck`. |
| `ENABLE_REGISTRATION` | Allow people to create an account with a password | `true` (default). The first account created this way becomes admin. When `false`, admins can still add people under **Users**, and SSO still creates accounts (see `OIDC_AUTO_CREATE_USERS`). |
| `ALLOWED_EMAIL_DOMAINS` | Restrict who can create an account with a password | Comma-separated domains, e.g. `example.com, example.org`. Does not apply to SSO or to people an admin adds. Empty = all. |
| `DEFAULT_LOCALE` | Language | `en` (default) or `sv`. `docker-compose.yml` uses `sv` unless `.env` says otherwise. |
| `DEFAULT_CURRENCY` | Currency when a link does not tell | Default `USD`. `docker-compose.yml` uses `SEK`. |
| `DEFAULT_VISIBILITY` | Visibility that new wishlists start with | `private` (default), `unlisted` or `public`. |
| `ITEMS_PER_PAGE` | Items a wishlist shows before **Show more** | Default `50`. |
| `ALLOW_CLAIMS` | Let people claim items | `true` (default). When off, nobody can claim or see claims, whatever the list says. Existing claims are kept and come back when it is turned on again. |
| `ALLOW_PUBLIC_CLAIMS` | Let people without an account claim items | `true` (default). |
| `ENABLE_GIFT_EXCHANGE` | Gift exchange module | `false` (default). `docker-compose.yml` turns it on. |
| `REGISTRATION_NOTIFY_URL` | Push message to the admin when someone creates an account | Address of an [ntfy](https://ntfy.sh) topic, e.g. `https://ntfy.sh/<long-secret-name>`. Install the ntfy app and subscribe to the same topic. The message contains the person's name. Anyone who knows the topic can read it, so pick a name that is hard to guess. Empty = off. |
| `NOTIFY_ADMINS_BY_EMAIL` | Email all admins when someone creates an account | `true` (default). Only does something when email is set up. |
| `RESEND_API_KEY` | Sends email through [Resend](https://resend.com): new accounts to the admins, and password resets | Create a key with sending access under [API keys](https://resend.com/api-keys). Empty = off. Password reset also needs `BASE_URL` to be the site's address. |
| `EMAIL_FROM` | Sender address | With Resend: an address on a [domain you verified](https://resend.com/domains), e.g. `WishDeck <wishdeck@example.com>`. If empty, emails only reach the address of your own Resend account. With a mail server: defaults to `SMTP_USERNAME`. |
| `SMTP_HOST` | Mail server to use instead of Resend | Ignored when `RESEND_API_KEY` is set. |
| `SMTP_PORT` | Mail server port | Default `587`. |
| `SMTP_SECURITY` | Mail server encryption | `starttls` (default), `tls` or `none`. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Mail server login | Leave empty if the server needs no login. |
| `OIDC_ENABLED` | Enable SSO login | `true`/`false`. |
| `OIDC_NAME` | Button label for the SSO button | e.g. `Microsoft` or `Entra ID`. |
| `OIDC_ISSUER_URL` | Provider Issuer (base URL) | e.g. `https://login.microsoftonline.com/<TENANT>/v2.0`. The discovery document is fetched from `<issuer>/.well-known/openid-configuration`. |
| `OIDC_CLIENT_ID` | OIDC client/application ID | Registered in your IdP. |
| `OIDC_CLIENT_SECRET` | OIDC client secret | Only needed for secret-based token exchange. |
| `OIDC_SCOPES` | Requested scopes | Default `openid email profile`. |
| `OIDC_AUTO_CREATE_USERS` | Create an account the first time someone signs in with SSO | `true` (default), also when `ENABLE_REGISTRATION` is off. |
| `OIDC_DEFAULT_ROLE` | Role for new SSO accounts | `user` (default) or `admin`. |
| `UMAMI_SRC`, `UMAMI_ID` | [Umami](https://umami.is) analytics | Script address and website ID. Empty = off. |
| `UMAMI_RECORDING_ENABLED` | Record sessions with Umami | `false` (default). |

### Notifications and email

When someone creates an account, admins see a badge on **Users**. Under
**Settings → Notifications to admins** they can also turn on:

- **Browser notifications**, separately on each device. The site must use HTTPS. On
  iPhone and iPad, first add WishDeck to the home screen and open it from there.
- **Email**, through Resend or your own mail server.
- **ntfy**, a push message to the ntfy app.

**Send a test** tries everything that is turned on and shows what failed.

When email is set up and `BASE_URL` is the site's address, the login page also
offers **Forgot password?**. The link in the email works once, for one hour.

### Single sign-on (OIDC)

The frontend reads its OIDC configuration from `GET /api/v1/auth/oidc/config`
at startup, so the **backend** `OIDC_*` variables are the single source of
truth. The frontend:

- Builds the login redirect from the provider's **discovery document**
  (works with Entra ID, Keycloak, Google, etc. — no hardcoded paths).
- Uses `window.location.origin + /oidc/callback` as the `redirect_uri`.
  This must be registered as a **reply URL** in your IdP.
- Exchanges the returned `code` at `/api/v1/auth/oidc/callback` and stores the
  session cookie.

An account is created the first time someone signs in with SSO, unless
`OIDC_AUTO_CREATE_USERS` is off. People who already have an account can always sign in: an account with the
same email is connected to SSO, and can then no longer be used with a password.
Create the first (admin) account with a password before you turn on SSO.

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

The same values can be filled in on the Settings page instead, without a restart.

## Mobile add-from-share

WishDeck can receive links from other apps via the Web Share Target API.

### Android

1. Install the PWA: open WishDeck in Chrome → **Add to Home screen**.
2. In any app (e.g. Chrome, YouTube, Twitter), tap **Share** and choose **WishDeck**.
3. WishDeck opens on the `/add` page with the URL and title pre-filled.
4. Pick a wishlist and tap **Save item**.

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

```bash
cp .env.example .env
docker compose up --build
```

This also reads `docker-compose.override.yml`, which reloads the code when it
changes:

- <http://localhost:9080>: the site
- <http://localhost:8000/docs>: the API and its documentation

If your browser does not keep you signed in over plain HTTP, set
`COOKIE_SECURE=false` in `.env`.

Tests:

```bash
cd backend && pip install -r requirements.txt -r requirements-dev.txt && pytest -q
cd frontend && npm install && npm test
```

The end-to-end tests in `e2e/` run with Playwright against the site on port 8080.
See [`.github/workflows/ci.yml`](.github/workflows/ci.yml) for how CI starts it.

See [`AGENTS.md`](AGENTS.md) for conventions on branches, commits, migrations and
releases, and [`frontend/CHANGELOG.md`](frontend/CHANGELOG.md) for what has changed.
