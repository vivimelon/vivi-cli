---
name: latest
description: Attach the user's newest screenshot or download. Use when the user types $latest or says "my latest screenshot/download", optionally with a count (n), "screenshots" or "downloads", and what to do with it.
---
1. List the newest files, newest first: `ls -t ~/Pictures/Screenshots/* ~/Downloads/* 2>/dev/null | head -5` (only the folder the user names, if they name one).
2. Open the most recent file (or the n most recent the user asks for). Look at images with the image viewer tool; read PDFs and office files with the matching skill.
3. Do what the user asked with it. If they asked nothing, say in one line what the file is and wait.
