# Elara Deploy — Free Hosting (Render)

Backend free hosting par lagane ki taiyaari ready hai: repo root mein
`render.yaml` hai. Prince ke paas pehle se Render account hai
(superz-digital-store.onrender.com), wahi use hoga.

## Sachhai pehle (free tier limits)

- Render free web service **15 minute idle ke baad so jata hai**; pehli
  request par **30–60 second** lag sakta hai (cold start). Recording upload
  us time slow lagega, data nahi khoyega (app queue kar leta hai).
- Free RAM **512 MB** hai. Ye backend bada hai (833 routes); boot test local
  par pass hai, lekin Render free par memory tight hogi — agar "Out of
  memory" aaye to paid plan (Starter, ~$7/month) lagega. Ye pehle din pata
  chal jayega.
- Free service ka disk temporary hai: restart par local files ud jayengi.
  Isliye asli data **Firebase Firestore** mein jana chahiye (neeche dekho).
- Groq free tier ki apni rate limits hain; zyada use par slow/429 aa sakta hai.

## Firebase: apna project banana padega (zaroori)

Emulator/demo project Render par nahi chalega: phone app ko asli login
(Firebase Auth) aur data save (Firestore) chahiye, emulator ka data restart
par ud jayega aur phone usse jud bhi nahi payega. Isliye Prince ko apna
free Firebase project banana hoga. Steps (phone/laptop browser se):

1. `console.firebase.google.com` kholo, Google account se login karo.
2. **Add project** dabao, naam `elara-app` likho, Continue, Create project.
3. Left menu mein **Build > Authentication** kholo, **Get started** dabao,
   **Email/Password** enable karo, Save.
4. Left menu mein **Build > Firestore Database** kholo, **Create database**,
   location **asia-south1 (Mumbai)** chuno, **Production mode**, Enable.
5. Upar gear icon > **Project settings** > **Service accounts** tab >
   **Generate new private key** dabao. Ek JSON file download hogi — ye
   password jaisi hai, kisi ko mat bhejo, chat mein mat dalo.
6. Project settings mein hi **Your apps** mein Android app add karo
   (package name app wala), `google-services.json` download karo — ye file
   Muse ko deni hogi taaki app rebuild mein lage (ye secret nahi hai).

## Render par service banana (Prince ke steps)

1. `dashboard.render.com` kholo, login karo.
2. **New +** > **Blueprint** dabao.
3. GitHub repo `motanisaad14-m/omi` chuno, branch `ai-listener/phone-first`.
4. Render `render.yaml` padhkar `elara-backend` service banayega aur env
   vars mangega. Ye bharo:
   - `GROQ_API_KEY` — tumhari Groq key (nayi key banana behtar, purani chat
     mein aayi thi)
   - `SERVICE_ACCOUNT_JSON` — Firebase wali JSON file ka poora text paste karo
   - `ENCRYPTION_SECRET` — koi bhi 32+ character ki random line khud banao
   - `FIREBASE_PROJECT_ID` — tumhara Firebase project id (jaise `elara-app-xxxxx`)
   - `FIREBASE_AUTH_PROJECT_ID` — wahi same id
5. **Apply / Create** dabao. Pehli build 10–20 minute le sakti hai.
6. Jab status **Live** ho, URL milega jaise
   `https://elara-backend.onrender.com` — ye URL Muse ko bhej do.

## Env vars (poori list)

| Var | Value |
|---|---|
| `GROQ_API_KEY` | secret, dashboard mein |
| `MODEL_QOS` | `groq` |
| `STT_PRERECORDED_MODEL` | `groq-whisper` |
| `MEMORY_ENABLED` | `on` |
| `SERVICE_ACCOUNT_JSON` | secret, Firebase service-account JSON text |
| `ENCRYPTION_SECRET` | secret, 32+ chars (boot fail hota hai iske bina — verified) |
| `FIREBASE_PROJECT_ID` | apna project id |
| `FIREBASE_AUTH_PROJECT_ID` | apna project id |

Optional baad mein: Redis (cache), Pinecone (memory vector search — Groq
embeddings nahi deta), Typesense (search), TTS key (bolkar jawab).

## App rebuild (URL milne ke baad, Muse karega)

GitHub Actions workflow `ai-listener-android-dev.yml` ko
`workflow_dispatch` se chalana hai `api_host` ki jagah Render host ke saath,
aur `OMI_API_BASE_URL=https://elara-backend.onrender.com/` ke saath build
hona chahiye. Note: abhi workflow `api_host` se `http://$API_HOST:8000/`
banata hai — HTTPS Render URL ke liye workflow mein chhota badlav lagega,
jo Prince ko GitHub web UI se karna hoga (Muse workflow file push nahi kar
sakta) ya Muse browser se karega. Saath mein Prince ki
`google-services.json` app mein lagani hogi taaki login usi Firebase
project se ho.

## Local boot test (2026-12-30)

Groq env ke saath `import main` local par pass: **833 routes load hue**.
`ENCRYPTION_SECRET` ke bina boot fail hota hai (verified) — isliye upar
list mein hai. Asli Render deploy abhi nahi hua; wo Prince ke dashboard
steps ke baad hoga.
