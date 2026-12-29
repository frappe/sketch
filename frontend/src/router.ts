import { createRouter, createWebHistory } from 'vue-router'

import { toSpaPath } from './afterLogin'

// The rewrite runs before createWebHistory reads the location, and the user
// never sees the old path.
const path = window.location.pathname
const spaPath = toSpaPath(path)
if (spaPath !== path) {
  window.history.replaceState({}, '', spaPath + window.location.search)
}

// The Viewer route /u/<username>/<slug> belongs to the Python renderer and is
// deliberately not claimed here.
//
// `meta.public` marks a route that renders with no session. `App.vue` reads it
// instead of bouncing every failed `get_session` to /login, and
// `sketch/www/sketch.py` PUBLIC_PATHS has to name the same paths, or the
// server sends the Guest away before the bundle loads. `hooks.py`
// `website_route_rules` has to name every route here, public or not, or a
// direct load of it is a 404.
const PrototypesScreen = () => import('./pages/PrototypesScreen.vue')

export const router = createRouter({
  history: createWebHistory('/'),
  routes: [
    {
      path: '/',
      name: 'Prototypes',
      component: PrototypesScreen,
    },
    // The gallery with the Settings dialog open over it (`AppSettings.vue`). The same component, so closing the dialog
    // and going back to / keeps the screen instead of drawing it again. Not an `alias`: the router reads an alias and
    // its path as one location, and refuses to move from /settings to / at all.
    {
      path: '/settings',
      name: 'Settings',
      component: PrototypesScreen,
    },
    // What is shared with the reader's organisation. Its address names no organisation: the server knows theirs.
    {
      path: '/organisation',
      name: 'Organisation',
      component: () => import('./pages/OrganisationScreen.vue'),
    },
    {
      path: '/feed',
      name: 'Feed',
      component: () => import('./pages/FeedScreen.vue'),
      meta: { public: true },
    },
    // The one step after a first sign-in: pick the username. A signed-in route (no `meta.public`), drawn with no top
    // bar (`App.vue`). `hooks.py` `website_route_rules` names it, so a direct load is not a 404.
    {
      path: '/welcome',
      name: 'Welcome',
      component: () => import('./pages/WelcomeScreen.vue'),
    },
    // The link that brings a colleague into an organisation, by its domain: /join/frappe.io. Signed in only, drawn like
    // the sign-in page. A Guest signs in first, and `sketch/www/sketch.py` answers a domain that can't be one with the
    // not-found page.
    {
      path: '/join/:domain',
      name: 'Join',
      component: () => import('./pages/JoinScreen.vue'),
    },
    // /about was a page of its own. Its links moved into the bar, so an old link
    // lands on the feed instead of a 404.
    { path: '/about', redirect: '/feed' },
    {
      path: '/changelog',
      name: 'Changelog',
      component: () => import('./pages/ChangelogScreen.vue'),
      meta: { public: true },
    },
    // System Manager only: `sketch/www/sketch.py` answers anybody else with the not-found page.
    {
      path: '/reports',
      name: 'Reports',
      component: () => import('./pages/ReportsScreen.vue'),
    },
    {
      path: '/features',
      name: 'Features',
      component: () => import('./pages/FeaturesScreen.vue'),
      meta: { public: true },
    },
  ],
})
