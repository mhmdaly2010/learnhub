# Interactive Learning Platform (Django)

A complete project: **backend + API + site pages + admin**. Arabic first (RTL).
Sections, courses and lessons are all added from the admin, without writing a line of code.

## What's in the project

| Part | Description |
|---|---|
| `courses/models.py` | Content structure: section → course → unit → lesson → step |
| `courses/admin.py` | The admin (Django admin), in Arabic |
| `courses/views.py` + `templates/` | Site pages (home, section, course, lesson) + JSON search |
| `courses/static/courses/app.css` | The whole design system (one system, light + dark) |
| `courses/static/courses/player.js` | The interactive lesson player (step by step) |
| `courses/static/courses/iso.js` | The animated isometric drawing engine |
| `courses/static/courses/progress.js` | Progress, dark mode, content tree, search dialog |
| `courses/api_urls.py` | The REST API (read only) |
| `courses/fixtures/v1_content.json` | First version content: 4 sections, 14 lessons |
| `courses/tests.py` | Automated tests |

Supported step types: note, phrase card (pronunciation, meaning and audio), dialog, step-by-step animated diagram, code with output, multiple-choice question, sentence building (drag or tap).
And for language courses: flip cards, fill the gap, matching, formatted table, and a timeline that moves with the steps (see "Stage mode" below).

## The site (front end)

The interface is built on an "old paper sheet" look: cream background, mono fonts for technical headings, hard shadows (no blur), and three columns: the content tree on the right, the lesson sheet in the middle, and the step explanation on the left.

The home page `/` opens the first lesson straight away (like a learning app, not a landing page).

- **Stage counters (HUD):** bars above the stage that update with every step (step number, progress, exercises, status) and flash when a value changes. You can customise them for any step from the "stage counters" field.
- **Step rail:** under the stage, numbered circles with step names and a progress bar. Tap any circle to go to its step.
- **Explanation panel:** a coloured chapter badge (problem/idea/technique/solution/review), explanation text with highlighted terms and inline code, a "key idea / note / watch out / next" card, and a "what changed" list built automatically from the scene motion or from a dedicated field.
- **Read aloud (TTS):** the speaker button in the explanation panel reads the step and highlights the part being spoken, with a voice picker (Arabic voices preferred). Phrase steps get a "listen to the pronunciation" button in the course language.
- **"You will learn" card:** the lesson goals, which tick themselves off as you pass the step each one is linked to.
- **Dark mode:** the moon button in the top bar, or `?theme=dark`. The choice is saved in the browser (`ls-theme`), and the switch happens with a circular transition from the button.
- **Search:** `Ctrl + K` (or `/`, or the search button) opens a quick search dialog that reads the `GET /api/search-index/` index once and filters in the browser: results grouped by section, lessons and ideas inside lessons (an idea takes you to its step `#/number`), match highlighting, and full keyboard navigation. It understands Arabic spelling variants (أ/إ/آ, ة/ه, ى/ي and diacritics).
- **Progress:** saved in `localStorage` under `ls-progress-v1`, and shown in the content tree and the collapsible "your progress" panel.
- **Link to a specific step:** `#/3` in the URL (or `?step=3`) opens the lesson at step 3.
- **Keyboard:** `←`/`→` to move (reversed correctly in Arabic), `R` to replay the motion, space to pause/play, `Home`/`End` for the first and last step.
- **Language menu:** 22 languages in the top bar: Arabic works, the rest show a "coming soon" message (like the exercises, design lab and summaries).
- **Mobile:** three layouts (desktop / tablet / mobile). On mobile the tree becomes a drawer, the stage counters scroll horizontally, the stage tools move to the bottom, and the fullscreen button expands the stage to the whole screen.
- **Stage:** zoom with the wheel, drag to pan, and a "fit" button that brings the drawing back into frame. "Replay" runs the step motion from the start, and "pause" freezes and resumes it.

### How the animated diagram is generated

There are no ready-made images. `iso.js` draws the scene from the element names you type in the step, and it works out each element's shape from its name:

| If the name contains | Shape |
|---|---|
| user, customer, people | a group of people |
| laptop, browser, device | a laptop |
| load balancer, balancer | a distribution node (hexagon) |
| database, db | a cylinder |
| cache, redis | a cylinder in a different colour |
| CDN, distribution network | a cloud |
| queue, kafka | a queue box |
| firewall, shield | a shield |
| server | a server box with 3 drawers |

Each step in the diagram sets which element numbers light up, and the rest fade out. Packets move along the dashed lines between the lit elements, and loop gently when nothing is happening. You can stop them with "pause", or restart with "replay" or `R`.

If you want a custom shape that is not in the list, write a name that contains the right keyword (for example "payment server" becomes a server box).

## Running it locally

You need Python 3.10 or newer.

```bash
cd learnhub
python -m venv venv
source venv/bin/activate          # on Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate          # set up the database
python manage.py seed_content     # load the first version's 14 lessons
python manage.py createsuperuser  # create your admin account
python manage.py runserver
```

- Site: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/
- API: http://127.0.0.1:8000/api/

Run the tests: `python manage.py test`

## Adding content from the admin

Open `/admin/` with the admin account.

1. **New section**: Sections → Add section. Write the name, emoji, and the identifier (lowercase English, for example `data-science`).
2. **Course**: inside the section, or from Courses → Add. Pick the colour, and if it is a language course pick the speech language (`en-US`, `de-DE`, `fr-FR`...). Tick "coming soon" if it is not ready.
3. **Unit**: inside the course page, add a unit with its title.
4. **Lesson**: inside the unit page, add a lesson (title + identifier + order).
5. **Lesson steps**: from the lesson page press "+" to add a step, and choose its type. The form shows only the fields that fit the type:
   - **Animated diagram**: write the drawing elements (one per line), then add steps under it. In each step write the numbers of the elements to light up (for example `1,2`) and the explanation.
   - **Dialog**: add the dialog lines (speaker A or B, the sentence, the translation).
   - **Question**: the options, one per line, and the number of the correct answer (1 for the first).
   - **Sentence building**: the correct sentence + optional extra words.
6. **Order and publishing**: the "order" column is edited straight from the list. Untick "published" to hide anything from the site.

Changes show on the site immediately.

> Important: the `seed_content` command is safe to repeat and does not touch what already exists, so your edits are kept. Do not use `--update` or `--reset` unless you want to wipe your edits to the original content.

## Importing a full course from a file (instead of filling every field)

Instead of entering field by field in the admin, write a section or a course with all its lessons in one JSON file and import it in one go. There is a ready example: `courses/fixtures/example_import.json` (it has every step type). Copy it and edit it.

### Two ways to import
1. **From the admin:** `/admin/` → Sections → the **"Import from file"** button → upload the file. There is a "check only" button that shows the result without saving, and you can download the example file from the same page.
2. **From the terminal:**
   ```bash
   python manage.py import_content my_course.json --dry-run   # check only
   python manage.py import_content my_course.json             # import
   python manage.py import_content my_course.json --update    # overwrite what exists
   ```

### Safety rules (import is safe to repeat)
- **By default:** any section/course/unit/lesson that exists with the same identifier (`id`) is skipped, so your admin edits are not lost. Only new items are added, and they go at the end of the order.
- **`--update`** (or the "overwrite" box in the admin): replaces existing lessons with the same identifier with the file's content.
- If the file has a mistake, the whole file is rejected and it tells you exactly where (section/course/lesson/step number) and nothing is saved.
- The same engine runs `seed_content` (the first version content).

### File shape
```json
{
  "sections": [{
    "id": "web", "name": "Web development", "icon": "🌐", "desc": "Section description",
    "courses": [{
      "id": "http", "name": "HTTP fundamentals", "badge": "WEB", "color": "#2563eb",
      "desc": "Course description", "speech": "", "soon": false,
      "units": [{
        "title": "Unit 1",
        "lessons": [{
          "id": "request-response", "title": "Request and response", "desc": "Short description",
          "steps": [ ... the steps ... ]
        }]
      }]
    }]
  }]
}
```
- `id` is lowercase English letters and dashes, and it appears in the URL. A lesson is unique inside its course, and a course is unique inside its section.
- **Adding a course to an existing section:** write the section with only its `id` (no `name`) and put the new course inside it. Same for an existing course when you want to add lessons to it.
- Optional: `"published": false` on a section/course/lesson hides it, and `"soon": true` on a course shows "coming soon".
- `speech` is the speech language for language courses: `en-US` or `de-DE`. Leave it `""` if it is not a language course.
- `mode` is the stage shape: `"diagram"` (default) or `"interactive"` for language courses. See the "Stage mode" section below.

### Step types (`type`)
| Type | Fields |
|---|---|
| `note` | `title`, `text` |
| `phrase` | `t` the phrase, `p` pronunciation in Arabic letters, `a` the meaning, `note` a note (optional), `n` number of dots for numbers (optional) |
| `dialog` | `lines`: a list of `["A", "the sentence", "the translation"]`, speaker `A` or `B` |
| `diagram` | `title`, `nodes` (a list of elements, at least two), `frames`: a list of `{"hl": [0,1], "text": "the explanation", "label": "arrow label (optional)"}` |
| `code` | `title`, `code`, `out` the output (optional), `text` an explanation (optional) |
| `quiz` | `q`, `opts` (a list of options), `ans`, `why` a comment (optional) |
| `build` | `prompt` what is asked, `answer` the correct sentence, `extra` distractor words (optional). The words are arranged by drag or by tap |
| `flashcards` | `cards`: a list of cards, each card `["front", "back", "hint (optional)"]` |
| `gap` | `text` the sentence (or sentences, one per line) with `___` in it, `answer` the answer (one line per sentence, and `|` between accepted answers), `opts` choices (optional, for one sentence), `note` a side note (optional) |
| `match` | `pairs`: a list of pairs `["the word", "the meaning"]` |
| `table` | `head` the column list, `rows` a list of rows (each row with the same number of columns) |
| `timeline` | `items`: a list of items `["the title", "the note (optional)"]`, and each item activates on its own with the step |

### Optional fields on any step
| Field | Shape | What it does |
|---|---|---|
| `chapter` | `"problem"` / `"idea"` / `"technique"` / `"solution"` / `"review"` / `"warn"` / `"recap"` / `"sand"` | The coloured chapter badge above the explanation (if empty it is guessed from the step type) |
| `callout` | `{"kind": "insight"\|"tip"\|"warn"\|"next", "text": "..."}` | A coloured card under the explanation (key idea / note / watch out / next) |
| `changes` | `[["+", "new server"], ["~", "load distribution"], ["-", "removed element"]]` | The "what changed" list (if empty on a diagram step it is built from the scene motion) |
| `metrics` | `[["requests", "1200/s"], ["status", "excellent"]]` | Custom stage counters instead of the default ones |

**Careful:** numbering here starts at **0**. In `quiz`, `"ans": 0` means the first option. In `diagram`, `"hl": [0]` means the first element in `nodes`. (In the admin numbering starts at 1, and the import converts it on its own.)


## Stage mode: animated diagram or interactive (for language courses)

Every course chooses the shape of the stage in the middle, and that field is called `mode` in the import file (or "stage shape" on the course page in the admin):

| `mode` | Stage | For |
|---|---|---|
| `diagram` (default) | The isometric animated drawing that moves frame by frame | Programming and technical courses |
| `interactive` | An interactive stage that changes with the step type | Language courses |

**What `interactive` does:**
- Explanation steps (`note`) appear as a formatted explanation card on the stage itself, instead of the general drawing.
- `flashcards`: a large card that flips (front = the word, back = the meaning + hint), a pronunciation button, and dots that show where you are in the deck.
- `gap`: a sentence (or more) with a gap, the learner types the word and presses "check", and more than one answer is accepted (`días|dias`).
- `match`: two columns, you tap the word and then its meaning; a wrong pair turns red, and the page counts the matches.
- `table`: a real table with a header row (for example base / past / past participle) and a pronunciation button on each row.
- `timeline`: a timeline with a dot that moves with every "next" press and an explanation under each point.
- `build`: now works with drag as well, not only with taps.
- The "listen to the pronunciation" button is on the cards, the dialog, the gap sentences and the table rows, and it uses the course's `speech` (`en-US`, `es-ES`, `de-DE`...).
- Stage tools that make no sense in language mode (pause motion, replay, fit) hide themselves.

**Formatting in the side panel (and on the stage) is automatic:** any line that starts with `- ` becomes a bullet list, any lines containing `|` become a table, and any line that starts with `### ` becomes a subheading. Ordinary text stays as it is, so old content does not change shape.

**Compatibility with old files:** any import file without `mode` stays on the animated diagram, and all the old types work as they are. All the new fields are optional.

There is a full example file for a language course with all these types: `courses/fixtures/example_language_import.json`.

**If you already have saved content and want to move it to interactive mode:**
```bash
python manage.py migrate                                   # adds the stage-shape column and the new fields
python manage.py import_content my_language_course.json --update   # --update so the existing course is updated
```
Take a copy of `db.sqlite3` (or of the database) before `--update`, because it replaces lessons with the same identifiers.

## The API

| Path | Description |
|---|---|
| `GET /api/sections/` | Sections and their courses |
| `GET /api/courses/?section=<slug>` | Courses |
| `GET /api/courses/<id>/` | A course with its units and lessons |
| `GET /api/lessons/<id>/` | A lesson with all its steps |
| `GET /api/search/?q=...` | Search in lessons and steps |
| `GET /api/search-index/` | A full index for quick search (`Ctrl+K`): lessons and their ideas with step numbers |

Read only (writing is from the admin). That lets you later build a React front end or a mobile app on the same content.

## Free deploy on Render (the recommended route)

The project is ready: it has `render.yaml` (Blueprint), `build.sh` and `start.sh`. The first run does it on its own: migrate, load the content (`seed_content`), and create the admin account. Nothing to type in a shell.

### Things you should know about the free plan (from Render's docs)

- The free service sleeps after 15 minutes without visits, and the first visit after that takes about a minute to wake up.
- Its files are temporary: any SQLite database is wiped on every restart. And Render's free Postgres database expires after 30 days. That is why you use a free permanent Postgres database from **Neon** or **Supabase** (step 2).
- Without `DATABASE_URL` the site runs for trying things out only, and your admin edits are lost on any restart (the base content is loaded again automatically).
- The free plan has no shell, so the admin account is created from environment variables.

### Steps

1. **Push the code to GitHub** (see the Git section below). The repo has to be on your account.
2. **Create a database**: sign up at https://neon.tech (free), create a new project, and copy the connection string (it starts with `postgresql://`).
3. On https://render.com sign up with your GitHub account, choose **New > Blueprint**, and pick the repo. Render reads `render.yaml` on its own.
4. It will ask you for two values:
   - `DJANGO_SUPERUSER_PASSWORD`: your password for the admin (user `admin`).
   - `DATABASE_URL`: the link you copied from Neon.
5. Press **Apply** and wait for the build (about two minutes). When it says Live, open the link `https://learnhub-xxxx.onrender.com`.
6. Open `/admin/` with the user `admin` and the password from step 4, and start adding content or importing a JSON file.
7. After the first sign-in you can remove `DJANGO_SUPERUSER_PASSWORD` from Environment if you like. The account stays in the database.

Updates after that: `git push` and the service deploys automatically.

### Deploy on PythonAnywhere (free plan with permanent SQLite)

The project is ready for PythonAnywhere: the settings read a `.env` file on their own, add the `USERNAME.pythonanywhere.com` domain automatically, and there is `pythonanywhere_wsgi.py` and `pythonanywhere_deploy.sh`.

1. **Open a Bash console** on PythonAnywhere, clone the project and create the virtualenv (Python 3.10 or 3.12):
   ```bash
   git clone https://github.com/USERNAME/learnhub.git
   cd ~/learnhub
   mkvirtualenv --python=/usr/bin/python3.12 learnhub-env
   ```
2. **Create a `.env` file** from the example and edit the values:
   ```bash
   cp .env.example .env
   python -c "import secrets;print('DJANGO_SECRET_KEY=' + secrets.token_urlsafe(50))" >> .env
   nano .env   # set DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS and DJANGO_SUPERUSER_PASSWORD
   ```
3. **Run the setup script** (it installs the packages, and runs `migrate`, `collectstatic`, `seed_content` and the admin account):
   ```bash
   bash pythonanywhere_deploy.sh
   ```
4. **From the Web tab** → **Add a new web app** → **Manual configuration** → pick the same Python version:
   - **Source code**: `/home/YOUR_USERNAME/learnhub`
   - **Virtualenv**: `/home/YOUR_USERNAME/.virtualenvs/learnhub-env`
   - **WSGI configuration file**: open the file and copy the content of `pythonanywhere_wsgi.py` after changing `YOUR_USERNAME`.
   - **Static files**: add the URL `/static/` and the path `/home/YOUR_USERNAME/learnhub/staticfiles`.
   - **Security**: turn on **Force HTTPS**.
   - Press **Reload**.
5. **Managing students and enrolment**: free registration is off by default (`ALLOW_REGISTRATION=0`). From `/admin/` create the student accounts or link them to the courses from the course page or the user page.
6. **After any update**: in the Bash console run:
   ```bash
   cd ~/learnhub && git pull && workon learnhub-env && bash pythonanywhere_deploy.sh
   ```
   Then press **Reload** from the **Web** tab.

### Other platforms

- **Railway / Fly.io / any Docker platform**: there is a `Dockerfile` and a `Procfile`. Same environment variables (`DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` and the admin variables).
- Vercel is not suitable for Django with a permanent database.

All the environment variables are explained in `.env.example`. The secret key is generated on its own on Render, and if you want to generate it yourself: `python -c "import secrets;print(secrets.token_urlsafe(50))"`.

## Git

The project comes as a ready git repo with a history of commits (`git log --oneline`). To push it to your own GitHub:

1. Create a new empty repo on https://github.com/new (without a README).
2. Inside the project folder, link your repo and push (change USERNAME):
   ```
   git remote add origin https://github.com/USERNAME/learnhub.git
   git branch -M main
   git push -u origin main
   ```
3. After any change: `git add -A && git commit -m "describe the change" && git push`.

`db.sqlite3`, `.env` and `staticfiles/` are ignored in `.gitignore`, so they are not pushed by mistake.

## Notes

- Learner progress (completed lessons) is saved in their browser (localStorage). There are no student accounts in this version.
- Phrase pronunciation uses the browser voices, and works if the device has a voice for that language.
- The Arabic letter pronunciation in the lessons is approximate and is worth your review.
