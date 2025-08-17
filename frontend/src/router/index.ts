import {createRouter, createWebHistory} from 'vue-router'

// Import views
import ChatView from '../views/ChatView.vue'
import DocumentsView from '../views/DocumentsView.vue'
import AdminView from '../views/AdminView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'chat',
      component: ChatView,
      meta: { title: 'Chat - Narada' }
    },
    {
      path: '/documents',
      name: 'documents',
      component: DocumentsView,
      meta: { title: 'Documente - Narada' }
    },
    {
      path: '/admin',
      name: 'admin',
      component: AdminView,
      meta: {
        title: 'Admin Dashboard - Narada',
        requiresAuth: true, // For future auth implementation
        adminOnly: true
      }
    },
    // Redirect old paths
    {
      path: '/chat',
      redirect: '/'
    }
  ]
})

// Set page title based on route meta
router.beforeEach((to, from, next) => {
  document.title = to.meta.title as string || 'Narada'
  next()
})

export default router
