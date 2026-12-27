# Putting Resonate online

The backend and database go on **Railway**, the frontend on **Vercel**. Do Railway first,
because Vercel needs the address Railway gives you. Allow about 20 minutes.

## 1. Railway: backend and database

### Create the service
1. In Railway, create a new project from the GitHub repo `sankar-mechengg/resonate-book-suggestion-app`.
2. Open the service, then **Settings**. Leave **Root Directory** as `/`.

Railway finds the `Dockerfile` in the root folder and builds only the backend from it.

> There is no `railway.json` on purpose. Railway stops supporting that file on 1 January 2027.

### Add the volume (do not skip this)
1. Right-click the empty canvas, or press Ctrl+K, and create a **Volume**.
2. Attach it to the service with the mount path `/data`.

The database file is stored there. **Without the volume, all accounts and conversations are
erased at every deploy.** The experimenter console shows a red warning if it is missing.

### Set the variables
In the service, open **Variables** and add:

| Variable | Value |
|---|---|
| `SIGNUP_SECRET_KEY` | The key you give to readers. You can change it later in the console |
| `EXPERIMENTER_USERNAME` | Your console username |
| `EXPERIMENTER_PASSWORD` | A long, unique password. It opens readers' private conversations |
| `APP_SECRET` | A long random text (see below). Keep it the same from now on |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | At least one. You can also add them later in the console |
| `GOOGLE_BOOKS_API_KEY` | Optional. Finds more covers |

To make a random text for `APP_SECRET`:

```powershell
-join ((1..48) | ForEach-Object { '{0:x}' -f (Get-Random -Maximum 16) })
```

Do not set `DEMO_MODE`, `DATA_DIR` or `PORT`.

### Settings worth changing
In the service **Settings**:
- **Healthcheck path:** `/api/health`
- **Watch paths:** `backend/**`, `database/**` and `Dockerfile`, so frontend changes do not restart the backend
- **Serverless / app sleeping:** off. A sleeping service would interrupt book searches

### Get the address
Under **Settings > Networking**, generate a domain. Open `https://YOUR-DOMAIN/api/health`. You
should see `{"status":"ok"}`.

## 2. Vercel: frontend

1. In Vercel, choose **Create New > Project** and import the same GitHub repo.
2. Next to **Root Directory**, choose **Edit** and select `frontend`. Vercel recognises Next.js.
3. Under **Environment Variables**, add:

   | Variable | Value |
   |---|---|
   | `BACKEND_URL` | `https://YOUR-DOMAIN` from Railway, without `/api` at the end |

4. Choose **Deploy**.

If you change `BACKEND_URL` later, redeploy. It is read when the site is built.

## 3. Check that it works

1. Open the Vercel address and go to `/experimenter`. Log in.
2. **Models:** press **Test** next to each model you plan to use. This makes a tiny real call.
3. **Limits:** check the daily spending cap. It starts at 20 USD.
4. Create a reader account with your sign-up key, have a short conversation, and find five books.
5. **Usage:** see what that search cost.
6. In Railway, redeploy the service, then log in again. If your account still exists, the volume works.

Both services redeploy by themselves when you push to `main`.

## Backups

In Railway, open the volume and turn on scheduled backups. That one file is the whole database.

## If something is wrong

| What you see | What to do |
|---|---|
| Vercel build stops with "BACKEND_URL is not set" | Add the variable (step 2) and redeploy |
| "Resonate is not answering right now" | Open `/api/health` on the Railway address. If it fails, read the Railway deploy logs. If it works, check `BACKEND_URL` |
| "Sign-up is closed" | Set `SIGNUP_SECRET_KEY` in Railway, or a key in the console |
| "not connected to an AI provider yet" | Add an AI key, then press **Test** in the console |
| Console login says to set the username and password | Set both `EXPERIMENTER_` variables in Railway |
| A key saved in the console shows as unreadable | `APP_SECRET` was changed. Enter the key again |
| Accounts vanished after a deploy | The volume is missing or not mounted at `/data` |
| A short interruption on every backend deploy | Normal. Railway stops the old version before the new one can use the volume |

## Keeping it safe

- Never commit `backend/.env`. Git already ignores it.
- Changing `EXPERIMENTER_PASSWORD` logs out every open console.
- If a sign-up key spreads too far, replace it in the console. Existing readers are not affected.
- Run one backend instance only. SQLite is a single file, and Railway does not allow replicas with a volume.
