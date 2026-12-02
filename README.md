# ernie55ernie.github.io
Home page for [http://ernie55ernie.github.io](https://ernie55ernie.github.io)

## Local development

This setup was tested with Ruby 2.6.10 and Bundler 1.17.2. If you need to
install that Bundler version, run `gem install bundler -v 1.17.2`.

From the repository root, install the dependencies from the committed `Gemfile.lock` and start Jekyll.

```sh
bundle _1.17.2_ install
bundle _1.17.2_ exec jekyll serve
```

On Apple silicon with macOS's system Ruby, use
`BUNDLE_FORCE_RUBY_PLATFORM=true bundle _1.17.2_ install` for the install step.
Building the native extensions locally requires a compiler such as the one in
the Xcode Command Line Tools.

Open [http://localhost:4000](http://localhost:4000) to preview the site.

For a one-off build, run `bundle _1.17.2_ exec jekyll build`. Jekyll writes the generated site to `_site/`.

## Deployment

The `Validate and deploy site` workflow (`.github/workflows/validate-site.yml`) builds every push to
`master`, checks its links, assets and math, and deploys that same build to GitHub Pages. For this, the
repository's Pages source (Settings > Pages) must be GitHub Actions.

### Reference

- [Creating a GitHub Pages site with Jekyll](https://docs.github.com/en/pages/setting-up-a-github-pages-site-with-jekyll/creating-a-github-pages-site-with-jekyll)
- [Jekyll serve fails on Ruby 3.0](https://github.com/jekyll/jekyll/issues/8523)
- [Symbols and Functions in KaTeX](https://utensil-site.github.io/available-in-katex/)

## Solved Environment Problems
- [Could not find commonmarker-0.17 1.3 in any of the sources](https://github.com/jekyll/jekyll/issues/7274)
- [Verifying Brave Rewards on GitHub Pages using Jekyll](https://www.derekcroote.com/2019/07/18/github-pages-brave.html)