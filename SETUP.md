# Setup (computer-la panna easy)

## 1. Instagram
- Pudhu ID create pannu. Settings > Account type > Professional (Creator) ku maathu.

## 2. Telegram (notification + approval)
- Telegram-la @BotFather > /newbot > kedaikkura token = TG_TOKEN
- Un bot-ku "hi" anuppu. Browser-la https://api.telegram.org/bot<TOKEN>/getUpdates open pannu.
  "chat":{"id": NUMBER} = TG_CHAT_ID

## 3. Gemini key
- aistudio.google.com > Get API key = GEMINI_KEY

## 4. Instagram token (pudhu apps: Unified login; business portfolio venum, token EAA nu aarambikkum)
- developers.facebook.com > My Apps > Create app > Instagram use case
- "API setup with Unified login" > business portfolio connect > configuration (System-user token, expiry Never) > Add account
- Generate token = IG_TOKEN ; adhu pakkathula irukkura account ID = IG_USER_ID

## 5. GitHub
- github.com-la account > New repository > **Public** (Instagram image-a edukka idhu venum)
- Indha zip-la ulla files ellam upload pannu. `.github/workflows/news.yml` path appadiye irukkanum
  (Add file > Create new file > andha path type panni paste pannalam).
- Settings > Secrets and variables > Actions > mela irukkura 5 secrets add pannu.
  Token-a file-la eppovum ezhudhaadha, enakkum anuppaadha.
- Settings > Actions > General > Workflow permissions > Read and write.
- Actions tab > news-bot > Run workflow. Telegram-la draft varum.

## Theriyanum
- ✅ click pannadhum adutha run-la post aagum (15-30 nimisham, sila neram adhigam).
- News 2 mani nerathukku oru vaati check aagum. Important illana edhuvum varaadhu.
- Gold / share / dollar numbers-a approve panradhukku munnadi oru vaati check pannu.
- Repo public, so drafts-um public-a theriyum.
- 24 mani nerathukku mela approve pannaadha news-a ❌ pannidu.
