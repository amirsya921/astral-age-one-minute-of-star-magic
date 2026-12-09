# Astral Age Sprint — handoff (keadaan 2026-12-09 ~11:45 UTC)

Repo entri (sudah publik, sudah berisi semua berkas):
  https://github.com/amirsya921/astral-age-one-minute-of-star-magic
Commit yang harus dikirim (ada di GitHub, memuat video.mp4, keyframes.jpg, main.py, make_video.py, LICENSE, README.md, .makefun/owner.json):
  46f2222a916d11a6c657d83f23dbaaa14db6d6cb
Berkas lokal (sandbox): /tmp/task-agent-runs/01a25a68-700f-763c-bff3-82469ff39bac/astral-age/
Sesi hasil ekspor sendiri: storage://agent/make-fun/astral-session.json (fileId nd_d0ccd252200b747913a846920a1491bb)
Prompt: storage://agent/make-fun/astral-prompt.txt
Kit: storage://agent/make-fun/kit-astral.tar.gz (atau https://make.fun/c/astral-age.../kit)

## Sisa satu langkah: bundle + submit
CLI wajib Node 22 (kalau Node 24, unggahan multipart terpotong):
  cd <kit> && npx -y node@22.23.4 cli/makefun.mjs bundle \
    --repo /tmp/task-agent-runs/01a25a68-700f-763c-bff3-82469ff39bac/astral-age \
    --session /tmp/task-agent-runs/01a25a68-700f-763c-bff3-82469ff39bac/astral-session.json \
    --harness today --provider <P> --model <M> --effort <E> \
    --prompt-file /tmp/task-agent-runs/01a25a68-700f-763c-bff3-82469ff39bac/prompt.txt \
    --prompt-origin other \
    --prompt-via "asisten pribadi pengguna mengirim build ini sebagai background task; kata-kata pengguna ada di prompt file" \
    --gap system-prompt="hosted platform agent: system prompt-nya tidak ditampilkan ke agen dan tidak bisa diekspor" \
    --mcp none --instructions none --redact "Amir Syarifudin" \
    --out /tmp/transcripts.tar.gz
lalu
  npx -y node@22.23.4 cli/makefun.mjs check --kit . --repo <repo> --transcripts /tmp/transcripts.tar.gz
  npx -y node@22.23.4 cli/makefun.mjs submit \
    --competition u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c \
    --repo-url https://github.com/amirsya921/astral-age-one-minute-of-star-magic \
    --commit 46f2222a916d11a6c657d83f23dbaaa14db6d6cb \
    --title "Star Magic pilot: a 44-second vertical 80s space-magic fantasy" \
    --bundle /tmp/transcripts.tar.gz --keypair <keypair akun>

## Yang masih kurang (bundle menolak tanpa ini)
provider, model, effort agen. Harness = "today" sudah terekam di sesi.
bundle: "the agent facts: 3 are neither declared nor recorded" -> --provider, --model, --effort.
Jawaban yang dibutuhkan: model tugas (task model) yang terpasang di pengaturan aplikasi Today.
Kalau id model diawali "claude-", provider terhitung "anthropic" (aturan kit); kalau tidak, provider harus disebut juga.
Effort: pakai --effort default hanya kalau memang tidak ada level khusus yang dipilih.

## Jangan ulangi
- Video & sheet sudah final (video.mp4 5,94 MB, 44 s, 1080x1920, H.264+AAC; keyframes.jpg 1004x886, 281 KB).
- Unggahan GitHub sudah rapi; git push dari sandbox gagal (TLS), pakai `gh api --method PUT .../contents/<path>`; badan permintaan > ~10 MB ditolak 413 (itu sebabnya video dikecilkan).
- Jangan pindahkan dana dari dompet make.fun, jangan klaim hadiah.
