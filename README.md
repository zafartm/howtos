# Howtos — site maintenance guide

This repository is the source of the **Howtos** blog (<https://zafartm.github.io/howtos/>),
a [Jekyll](https://jekyllrb.com/) site themed with
[jekyll-theme-chirpy](https://github.com/cotes2020/jekyll-theme-chirpy) **7.6.0**.
It builds in GitHub Actions and is served by GitHub Pages; every push to
`master` rebuilds and deploys automatically (typical cycle: 1.5–3.5 minutes).

Everything described here is repo-level: the build needs only Docker *or* a
system Ruby, and the CI workflow is self-contained, so the same steps work on
any machine.

## Table of contents

- [How the site works](#how-the-site-works)
- [Repository layout](#repository-layout)
- [The Chirpy theme and our overrides](#the-chirpy-theme-and-our-overrides)
- [Configuration decisions in `_config.yml`](#configuration-decisions-in-configyml)
- [Brand images: avatar, favicons, OG card](#brand-images-avatar-favicons-og-card)
- [Adding a new post](#adding-a-new-post)
- [Testing and previewing locally](#testing-and-previewing-locally)
- [Build and deploy (GitHub Actions)](#build-and-deploy-github-actions)
- [Pitfalls and maintenance notes](#pitfalls-and-maintenance-notes)

## How the site works

- **Engine:** Jekyll 4.x with the Chirpy 7.6.0 theme gem. The theme version is
  pinned in `.github/workflows/pages.yaml`, which gem-installs it at build
  time; there is no `Gemfile`, so CI does not depend on one.
- **Plugins:** `jekyll-paginate` (home feed), `jekyll-seo-tag` (meta tags from
  front matter), `jekyll-archives` (the `/tags/:name/` and `/categories/:name/`
  pages), `jekyll-sitemap`, `jekyll-include-cache`.
- **URLs:** every post lives at `/:year/:month/:day/:title.html` because the
  `permalink` is pinned in `_config.yml` (see below). Pages (tabs) live at
  `/:title/`.
- **SEO:** each post carries `title`, `description`, `categories`, `tags`.
  A site-wide social card (`assets/img/og-default.png`) is injected into every
  page's `og:image`/`twitter:image` via a global `defaults` scope, so
  `twitter:card=summary_large_image` fires everywhere without per-post work.
- **Deploy:** pushing to `master` triggers `pages.yaml`, which builds the site
  and hands `_site` to GitHub Pages. There is no manual publish step.

## Repository layout

```
_config.yml                  site config (title, permalink pin, defaults, archives, analytics)
index.html                  home feed (front matter only: layout: home)
_posts/YYYY-MM-DD-slug.md   the articles; filename date is the URL date
_layouts/                   site-level theme overrides (see below)
_includes/metadata-hook.html  mermaid + ELK loader appended to every <head>
_tabs/                      archives / categories / tags pages
assets/img/                 brand images (avatar.gif, favicons/, og-default.png)
scripts/                    generators for brand images and the OG card
.github/workflows/           pages.yaml (build+deploy), healthcheck.yaml (scheduled sample)
```

`_site/` and `.jekyll-cache/` are build output and gitignored.

## The Chirpy theme and our overrides

The theme is consumed as a gem, so the theme's own files stay pristine.
Anything site-specific goes into same-named paths in the repo, which take
precedence over the gem:

- `_layouts/home.html` and `_layouts/post.html` — copies of the theme's 7.6.0
  layouts with the **`page.image` rendering blocks removed**. Chirpy treats the
  `image` front-matter key as a *visible* preview image (hero on post pages,
  preview column on home cards); this site uses that key solely as the
  jekyll-seo-tag source for the head-only social card, so the blocks were
  stripped. Each file carries a comment explaining this. **Re-diff these two
  files against the theme whenever the theme version is bumped.**
- `_includes/metadata-hook.html` — the theme's placeholder include, filled in
  to load mermaid 11 + the ELK layout engine and turn ```mermaid blocks into
  SVG diagrams. It is only fetched on pages that contain a mermaid block.
- There is deliberately no site-level `_includes/header.html` or
  `_includes/google-analytics.html`: the theme's own includes
  (`analytics/google.html` etc.) are used as-is, driven by `_config.yml`.

## Configuration decisions in `_config.yml`

- `permalink: /:year/:month/:day/:title.html` — **pinned on purpose.** Jekyll's
  default `date` style is `/:categories/:year/:month/:day/:title.html`, which
  silently inserts a category segment into every post URL the moment posts have
  categories, changing already-indexed URLs. The pin keeps URLs stable, and the
  hardcoded cross-links between posts depend on it.
- `defaults` scopes: a site-wide `image:` (the OG card) for every page; posts get
  `layout: post`, `comments: false`, `toc: true` without repeating it in
  front matter; tabs get `layout: page` and `/:title/` permalinks.
- `kramdown.syntax_highlighter_opts.block.line_numbers: true` — makes Rouge
  emit the `<pre>`-wrapped rouge-table structure that the theme's compress
  layout protects. Without it the HTML minifier collapses newlines inside code
  blocks into single spaces.
- `jekyll-archives` generates the tag/category index pages at
  `/tags/:name/` and `/categories/:name/`.
- `analytics.google.id` — GA4; the theme's analytics include emits the tag.
- `avatar: /assets/img/avatar.gif` — the blinking bash-prompt mark (below).

## Brand images: avatar, favicons, OG card

All generated by committed scripts (Python with PIL and fontTools, using system
fonts); rerun them after any design change and commit the outputs:

- `scripts/make-brand-images.py` → `assets/img/avatar.gif` (animated: a white
  `$` with a blinking block cursor, like a shell prompt; browsers animate GIFs
  but never favicons) and the full favicon set under
  `assets/img/favicons/` (png/ico/svg/webmanifest). The field color is the
  dark-mode theme background; the group is scaled so the theme's circular
  sidebar clip can never cut the cursor corners.
- `scripts/make-og-image.py` → `assets/img/og-default.png`, square 1200×1200.
  Square on purpose: Slack center-crops unfurled OG images to a square, which
  sliced the sides of a 1.91:1 card; the square source survives every crop
  shape (the text stack is centered, so a 1.91:1 band crop only trims
  background).

## Adding a new post

1. Create `_posts/YYYY-MM-DD-slug.md`. The filename date becomes the URL
   (`/:year/:month/:day/:title.html` — automatic, see permalink pin).
2. Front matter:

   ```yaml
   ---
   layout: post          # optional: the posts defaults scope already sets it
   title: "How to …"     # the single H1; never repeat it as `#` in the body
   description: "One-sentence summary, ~150 chars."   # feeds meta description + SEO tag
   categories: [kubernetes]                    # small taxonomy (see below)
   tags: [kubernetes, ssh, networking]         # controlled vocabulary (see below)
   ---
   ```

3. **House style:** open with a 2–3 sentence intro paragraph (the first thing
   readers and search engines see); exactly one `<h1>` per page (the theme
   renders it from `title` — a body H1 would duplicate it); keep headings at
   `##` and below.
4. **Categories** (keep the taxonomy small): `ai`, `build`, `cloud`,
   `databases`, `devops`, `kubernetes`, `linux`.
5. **Tags** (reuse existing ones so tag pages group related posts):
   `ai`, `azure`, `authentication`, `cli`, `clojure`, `database`, `debian`,
   `deployment`, `docker`, `ingress`, `java`, `leiningen`, `linux`, `llm`,
   `mcp`, `migration`, `mongodb`, `networking`, `ollama`, `s3`, `ssh`, `ssl`,
   `storage`, `vm`.
6. Cross-links between posts can use the pinned URL scheme directly, e.g.
   `{{ site.baseurl }}/2026-12-30/some-post.html`.
7. Preview locally (next section), then push to `master` — that *is* the
   publish step.

## Testing and previewing locally

Two equivalent, machine-independent options. Both mirror the exact gem
combination CI uses (Jekyll 4.4.1 + Chirpy 7.6.0).

**Option A — Docker (no Ruby install needed):**

```sh
# one-off build into _site/
docker run --rm --entrypoint sh \
  -e JEKYLL_ENV=production -e GEM_HOME=/tmp/gems \
  -e GEM_PATH=/tmp/gems:/usr/local/bundle \
  -v "$PWD:/srv/jekyll" -w /srv/jekyll jekyll/jekyll:4.4.1 \
  -c 'gem install --no-document --install-dir /tmp/gems jekyll-theme-chirpy -v 7.6.0 \
      && gem install --no-document --install-dir /tmp/gems bigdecimal \
      && jekyll build --disable-disk-cache'

# live preview with auto-regeneration at http://localhost:4000/howtos/
docker run --rm --entrypoint sh -p 4000:4000 \
  -e JEKYLL_ENV=development -e GEM_HOME=/tmp/gems \
  -e GEM_PATH=/tmp/gems:/usr/local/bundle \
  -v "$PWD:/srv/jekyll" -w /srv/jekyll jekyll/jekyll:4.4.1 \
  -c 'gem install --no-document --install-dir /tmp/gems jekyll-theme-chirpy -v 7.6.0 \
      && gem install --no-document --install-dir /tmp/gems bigdecimal \
      && jekyll serve --host 0.0.0.0 --livereload'
```

**Option B — system Ruby (≥ 3.0):**

```sh
gem install --no-document jekyll-theme-chirpy -v 7.6.0 bigdecimal
jekyll serve   # http://localhost:4000/howtos/
```

Before pushing a post, it is worth checking:

- exactly one `<h1>` on the post page (`grep -c '<h1' _site/…`)
- `meta description` present and sane; tag/category links resolve
- code blocks keep their newlines; mermaid blocks render
- after pushing: `gh run list` (or the Actions tab), then `curl` the live URL

Note: building with Docker as root on Linux leaves `_site/`/`.jekyll-cache/`
root-owned; both are gitignored, so this is harmless. If that bothers you,
add `--user "$(id -u):$(id -g)"` to the `docker run` command (as CI does).

## Build and deploy (GitHub Actions)

`.github/workflows/pages.yaml`, triggered on every push to `master` (plus
manual `workflow_dispatch`):

1. checkout
2. build inside `jekyll/jekyll:4.4.1` Docker with `JEKYLL_ENV=production`:
   gem-install the pinned theme 7.6.0 + `bigdecimal`, then `jekyll build`
3. `actions/upload-pages-artifact` hands `_site` to GitHub Pages
4. `actions/deploy-pages` publishes

`concurrency` prevents overlapping deploys. `.github/workflows/healthcheck.yaml`
is a scheduled sample healthcheck; it does not gate deploys.

If the live site lags a push by a couple of minutes, that is normal.

## Pitfalls and maintenance notes

- **Never put `//` line comments inside anything the compress layout minifies**
  (notably `_includes/metadata-hook.html` and any inline `<script>`). The
  theme's jekyll-compress-html collapses newlines, so a `//` comment swallows
  the rest of the script. Keep such scripts comment-free entirely.
- **Bumping the theme version:** install the new version locally, diff the
  theme's `_layouts/home.html` / `_layouts/post.html` against our overrides
  (the `page.image` blocks must stay removed), update the version in
  `pages.yaml`, and re-run both generator scripts if fonts/colors changed.
- **Post URLs stay stable only because of the permalink pin;** keep
  `_config.yml`'s `permalink` exactly as configured.
- **Favicons never animate** in browsers; the blink lives only in
  `avatar.gif`. Keep both in sync via the generator.