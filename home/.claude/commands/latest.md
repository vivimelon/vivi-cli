---
description: Attach my newest screenshot or download (optionally: how many, or "downloads"/"screenshots")
argument-hint: "[n] [screenshots|downloads] [what to do with it]"
---
Newest files (screenshots and downloads, newest first):

!`ls -t ~/Pictures/Screenshots/* ~/Downloads/* 2>/dev/null | head -5`

Open the most recent file from the list above (or the n most recent / only the folder I name in "$ARGUMENTS") with the Read tool. Images and PDFs read directly; for .docx/.xlsx/.pptx use the matching skill. Then do what I asked in "$ARGUMENTS"; if I asked nothing, say in one line what the file is and wait.
