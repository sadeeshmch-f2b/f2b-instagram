# Daily Instagram post for @f2bconnect

A GitHub Actions job (`.github/workflows/instagram.yml`) makes one post every evening:

| Mon | Tue | Wed | Thu | Fri | Sat | Sun |
|---|---|---|---|---|---|---|
| product | crop care | rental | news | buyer's need | video (Reel) | app feature |

If a topic has nothing suitable, a crop or cattle care tip is posted instead. An item is not repeated
while it is among the latest 100 posts.

- `content.py`: topics, news word filter, captions. People's names and phone numbers are never used.
- `make_image.py`: the picture
- `post.py`: Meta's API. `python3 post.py samples 2026-12-28 7` makes a week of samples in `out/`.
- `data/care.json`: tips exported from the app's Crop Care and Cattle Care

## Settings (repository → Settings → Secrets and variables → Actions)

- Secret `INSTAGRAM_TOKEN`: the access token from Meta's page for the app "F2B Connect Poster".
- Secret `F2B_READ_KEY`: lets the job read listings and videos. Without it those days get care tips.
- Variable `INSTAGRAM_LIVE`: `yes` turns the daily post on; anything else turns it off.

Never put a token in a file here.

By hand: Actions → instagram → **Run workflow**. `check` posts nothing; `post` posts today's post now,
unless it is already there. If a run fails, GitHub emails the repository's owner.

Fonts: Noto Sans Tamil and Roboto Flex, SIL Open Font License 1.1 (https://openfontlicense.org).
Care photos: Wikimedia Commons; author and licence are in `data/care.json` and in each caption.
