frappe-ui's `Kanban`, copied from pull request frappe/frappe-ui#1448 until it is released as `frappe-ui/kanban`.
Two things differ: the import paths, and the `<style>` blocks, which live in `styles.ts` because the Runtime build keeps
no component CSS. When it ships, delete this folder and import the parts from there in `../Board.vue`.
