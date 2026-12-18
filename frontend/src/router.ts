import {
  createRouter,
  createWebHistory,
  type RouteLocationNormalized,
  type RouteLocationRaw,
} from 'vue-router';

import { useAuth } from '@/auth/useAuth';
import AccountView from '@/views/AccountView.vue';
import AlbumListView from '@/views/AlbumListView.vue';
import AlbumFormView from '@/views/AlbumFormView.vue';
import AlbumView from '@/views/AlbumView.vue';
import ArtistView from '@/views/ArtistView.vue';
import CollectionListView from '@/views/CollectionListView.vue';
import CollectionView from '@/views/CollectionView.vue';
import ImportView from '@/views/ImportView.vue';
import LoginView from '@/views/LoginView.vue';
import NeedsReviewView from '@/views/NeedsReviewView.vue';
import NotFoundView from '@/views/NotFoundView.vue';
import SignupView from '@/views/SignupView.vue';
import TermFormView from '@/views/TermFormView.vue';
import TermListView from '@/views/TermListView.vue';
import TermView from '@/views/TermView.vue';
import TrackView from '@/views/TrackView.vue';

declare module 'vue-router' {
  interface RouteMeta {
    readonly requiresAuth?: boolean;
    readonly staffOnly?: boolean;
    readonly guestOnly?: boolean;
  }
}

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', name: 'albums', component: AlbumListView },
    {
      path: '/albums/:id(\\d+)',
      name: 'album',
      component: AlbumView,
      props: readIdParam,
    },
    {
      path: '/albums/:id(\\d+)/edit',
      name: 'album-edit',
      component: AlbumFormView,
      props: readIdParam,
      meta: { requiresAuth: true, staffOnly: true },
    },
    {
      path: '/artists/:id(\\d+)',
      name: 'artist',
      component: ArtistView,
      props: readIdParam,
    },
    {
      path: '/tracks/:id(\\d+)',
      name: 'track',
      component: TrackView,
      props: readIdParam,
    },
    { path: '/terms', name: 'terms', component: TermListView },
    {
      path: '/terms/:id(\\d+)',
      name: 'term',
      component: TermView,
      props: readIdParam,
    },
    {
      path: '/terms/:id(\\d+)/edit',
      name: 'term-edit',
      component: TermFormView,
      props: readIdParam,
      meta: { requiresAuth: true, staffOnly: true },
    },
    {
      path: '/review',
      name: 'review',
      component: NeedsReviewView,
      meta: { requiresAuth: true, staffOnly: true },
    },
    {
      path: '/search',
      name: 'import',
      component: ImportView,
      meta: { requiresAuth: true, staffOnly: true },
    },
    {
      path: '/collections',
      name: 'collections',
      component: CollectionListView,
      meta: { requiresAuth: true },
    },
    {
      path: '/collections/:id(\\d+)',
      name: 'collection',
      component: CollectionView,
      props: readIdParam,
      meta: { requiresAuth: true },
    },
    {
      path: '/account',
      name: 'account',
      component: AccountView,
      meta: { requiresAuth: true },
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { guestOnly: true },
    },
    {
      path: '/signup',
      name: 'signup',
      component: SignupView,
      meta: { guestOnly: true },
    },
    { path: '/:path(.*)*', name: 'not-found', component: NotFoundView },
  ],
});

router.beforeEach(async (to) => {
  const auth = useAuth();
  await auth.ready;
  return findRedirect(to, {
    isAuthenticated: auth.isAuthenticated.value,
    isStaff: auth.isStaff.value,
  });
});

type Viewer = { readonly isAuthenticated: boolean; readonly isStaff: boolean };

function findRedirect(
  to: RouteLocationNormalized,
  viewer: Viewer,
): RouteLocationRaw | true {
  if (to.meta.requiresAuth && !viewer.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } };
  }
  if (to.meta.staffOnly && !viewer.isStaff) {
    return { name: 'not-found', params: { path: to.path.slice(1).split('/') } };
  }
  if (to.meta.guestOnly && viewer.isAuthenticated) {
    return { name: 'albums' };
  }
  return true;
}

function readIdParam(route: RouteLocationNormalized): { id: number } {
  return { id: Number(route.params.id) };
}
