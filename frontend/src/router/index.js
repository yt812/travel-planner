import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('../pages/HomePage.vue')
  }
]

export default createRouter({
  history: createWebHistory(),
  routes
})
