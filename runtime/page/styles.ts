// The heading face, the pen, and what a class cannot say about them. Added when the module loads, before the page
// mounts, so the first paint has it. build.sh copies the fonts beside this module: no other site is asked for them. The
// browser fetches a face only when text on the page uses it, so a page without a pen part never loads Caveat. A name is
// fetched once a year (sketch/runtime_assets.py), so a changed font needs a new name.
const face = (family: string, file: string, weight: number) => `
@font-face {
  font-family: ${family};
  font-weight: ${weight};
  font-display: swap;
  src: url('${new URL(file, import.meta.url)}') format('woff2');
}`

const style = document.createElement('style')
style.dataset.sketch = 'page'
style.textContent = `${face('Newsreader', './Newsreader.woff2', 500)}${face('Caveat', './Caveat-SemiBold.woff2', 600)}
.page-heading {
  font-family: Newsreader, Georgia, serif;
  font-weight: 500;
  font-optical-sizing: auto;
  line-height: 1.25;
  letter-spacing: -0.005em;
}
h1.page-heading {
  line-height: 1.18;
  letter-spacing: -0.015em;
}
.page-pen {
  font-family: Caveat, 'Bradley Hand', cursive;
  font-weight: 600;
  line-height: 1.1;
}`
document.head.append(style)
