// The <style> blocks of frappe-ui's Kanban, as they are in frappe/frappe-ui#1448.
export const KANBAN = `:where([data-slot=kanban-column]){min-width:17.5rem}
[data-slot=kanban-column][data-variant=ghost]::before{content:'';position:absolute;inset:0;z-index:-1;border-radius:inherit;background:linear-gradient(to bottom,var(--surface-gray-1),var(--surface-base));opacity:0;transition:opacity 150ms ease-out}
[data-slot=kanban-column][data-variant=ghost]:hover::before,[data-slot=kanban-column][data-variant=ghost][data-over]::before{opacity:1}
[data-slot=kanban][data-dragging] [data-variant=ghost]:not([data-over])::before{opacity:0}
.kanban-lift{animation:kanban-lift 180ms cubic-bezier(.2,0,0,1)}@keyframes kanban-lift{from{transform:none;box-shadow:none}}
.kanban-move,.kanban-enter-active{transition:transform 220ms cubic-bezier(.2,0,0,1),opacity 220ms cubic-bezier(.2,0,0,1)!important}
.kanban-enter-from{opacity:0}.kanban-enter-from:not([data-dragging]){transform:scale(.97)}
.kanban-leave-active{position:absolute;visibility:hidden;transition:none!important}
.kanban-enter-active.kanban-landed{transition:none!important}.kanban-enter-from.kanban-landed{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){[data-slot=kanban-column][data-variant=ghost]::before,.kanban-move,.kanban-enter-active{transition:none!important}.kanban-lift{animation:none}}`
