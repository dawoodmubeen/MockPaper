import {workspace, dashboard} from './workspace.js'
import {client} from './appwrite.js'

const screen = document.querySelector('.page-section')
const status = document.querySelector('[role=status]')
const nav = document.querySelector('.site-nav')
const menuToggle = document.querySelector('.menu-toggle')
const fields = {display_name:'Display name', institution:'Institution', study_level:'Study level', bio:'Bio'}
let user, revision = 0

if (menuToggle) {
  menuToggle.onclick = () => {
    const open = nav.classList.toggle('open')
    menuToggle.setAttribute('aria-expanded', String(open))
  }
}

async function api(path, method='GET', data) {
  const multipart = data instanceof FormData
  const headers = {'X-MockPaper':'1'}
  if (!multipart) headers['Content-Type']='application/json'
  const response = await fetch('/api/'+path, {
    method, headers, body:multipart ? data : JSON.stringify(data)
  })
  const result = await response.json()
  if (!response.ok) {
    if (result.code==='auth' && user) {
      user=null
      render()
    }
    throw result
  }
  return result
}

function showError(error) {
  status.textContent = error.message || 'Connection failed. Please retry.'
}

function text(tag, value, parent=screen) {
  const node = document.createElement(tag)
  node.textContent = value
  parent.append(node)
  return node
}

function link(parent, label, target) {
  text('a', label, parent).href = '#'+target
}

function form(title, labels, submit) {
  text('h1', title)
  const element = document.createElement('form')
  screen.append(element)
  for (const [key, label] of Object.entries(labels)) {
    const input = document.createElement(key==='bio' ? 'textarea' : 'input')
    input.name = key
    input.required = key==='display_name'
    input.maxLength = {institution:160, study_level:80, bio:500}[key] || 128
    input.value = user?.profile[key] || ''
    text('label', label, element).append(input)
  }
  const button = text('button', title, element)
  element.onsubmit = async event => {
    event.preventDefault()
    if (button.disabled) return
    const version=revision
    button.disabled = true
    status.textContent = 'Please wait…'
    try {
      await submit(Object.fromEntries(new FormData(element)), version)
    } catch (error) {
      showError(error)
    } finally {
      button.disabled = false
    }
  }
}

function auth() {
  const shell = text('div', '')
  shell.className = 'auth-shell'

  const hero = text('article', '', shell)
  hero.className = 'hero'
  const badge = text('span', 'Exam Preparation Platform', hero)
  badge.className = 'badge hero-badge'
  text('h1', 'Organize your syllabus, extract PDFs, and build practice papers.', hero)
  text('p', 'MockPaper helps students structure their subjects, extract searchable text from syllabus and past-paper PDFs, and author complete practice examinations with MCQs, short questions, and long questions.', hero)

  const button = document.createElement('button')
  button.className = 'google-btn'
  button.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5c-.3 1.5-1.1 2.8-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5H1.3v3.1C3.3 21.3 7.3 24 12 24z"/><path fill="#FBBC05" d="M5.3 14.3c-.2-.7-.4-1.5-.4-2.3s.2-1.6.4-2.3V6.6H1.3C.5 8.2 0 10 0 12s.5 3.8 1.3 5.4l4-3.1z"/><path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4C18 1.2 15.2 0 12 0 7.3 0 3.3 2.7 1.3 6.6l4 3.1c.9-2.9 3.6-4.9 6.7-4.9z"/></svg><span>Continue with Google</span>`
  hero.append(button)

  const grid = text('div', '', shell)
  grid.className = 'feature-grid'
  for (const [title, desc] of [
    ['Subject Workspace', 'Organize courses, course codes, and active or archived study tracks in one private dashboard.'],
    ['PDF Text Extraction', 'Upload text-based syllabus and past-paper PDFs with automatic page-by-page extraction.'],
    ['Paper Authoring', 'Configure difficulty, duration, and marks with MCQs, short answers, and long questions.'],
  ]) {
    const card = text('article', '', grid)
    card.className = 'feature-card'
    text('h3', title, card)
    text('p', desc, card)
  }

  button.onclick = async () => {
    button.disabled = true
    status.textContent = 'Connecting to Google…'
    try {
      const {url} = await api('auth/google','POST')
      location.assign(url)
    } catch (error) {
      showError(error)
      button.disabled = false
    }
  }
}

async function list(cursor) {
  const version = revision
  screen.replaceChildren()
  text('h1','Application users')
  status.textContent='Loading users…'
  try {
    const page = await api('admin/users'+(cursor?'?cursor='+encodeURIComponent(cursor):''))
    if (version!==revision) return
    status.textContent=''
    const ul = text('ul','')
    for (const member of page.users) text('li', member.email+' · '+member.role, ul)
    if (cursor) text('button','First page').onclick=()=>list()
    if (page.next_cursor) text('button','Next page').onclick=()=>list(page.next_cursor)
  } catch (error) {
    if (error.code==='auth') return
    showError(error)
  }
}

function studentDashboard() {
  const head = text('div', '')
  head.className = 'page-head'
  const left = text('div', '', head)
  text('h1', 'Student Dashboard', left)
  text('p', 'Welcome back, ' + user.profile.display_name, left)

  const actions = text('div', '', head)
  actions.className = 'row'
  for (const [label, target, cls] of [
    ['+ New Subject', 'subjects/new', 'btn'],
    ['+ Upload PDF', 'documents/new', 'btn btn-secondary'],
    ['+ New Exam', 'examinations/new', 'btn btn-outline'],
  ]) {
    const a = text('a', label, actions)
    a.href = '#' + target
    a.className = cls
  }

  const card = text('article', '')
  card.className = 'card'
  text('h2', 'Your Profile', card)
  text('p', user.email, card)
  const meta = [user.profile.institution, user.profile.study_level].filter(Boolean).join(' · ')
  if (meta) text('p', meta, card)
  const editLink = text('a', user.profile.institution && user.profile.study_level ? 'Edit profile' : 'Complete your profile', card)
  editLink.href = '#edit'
  editLink.className = 'btn btn-outline'

  dashboard()
}

function adminDashboard() {
  text('h1','Admin dashboard')
  text('p','Welcome, '+user.profile.display_name)
  const card = text('article','')
  text('h2','User directory',card)
  text('p','Review account emails and assigned roles.',card)
  link(card,'View application users','users')
}

function render() {
  revision++
  screen.replaceChildren()
  nav.replaceChildren()
  status.textContent=''
  if (nav.classList.contains('open')) {
    nav.classList.remove('open')
    if (menuToggle) menuToggle.setAttribute('aria-expanded', 'false')
  }
  const route = location.hash.slice(1) || 'dashboard'
  if (!['dashboard','student','admin','profile','edit','users','login','login-failed'].includes(route) && !workspace.matches(route)) return text('h1','Page not found')
  if (!user) {
    if (!['login','login-failed'].includes(route)) {
      location.hash='login'
      return
    }
    if (route==='login-failed') status.textContent='Google sign-in failed or expired. Please try again.'
    return auth()
  }
  const admin = user.role==='admin'
  const home = admin ? 'admin' : 'student'
  link(nav,'Dashboard',home)
  if (route==='dashboard' || route==='login') {
    location.replace('#'+home)
    return
  }
  if (route==='login-failed') return text('h1','Sign-in failed')
  link(nav,'Profile','profile')
  if (admin) link(nav,'Users','users')
  else for (const name of workspace.names) link(nav, name[0].toUpperCase()+name.slice(1),name)
  const logout = text('button','Sign out',nav)
  logout.className = 'outline'
  logout.onclick = async () => {
    logout.disabled=true
    try {
      await api('auth/logout','POST')
      user=null
      location.hash='login'
      render()
      status.textContent='Signed out.'
    } catch (error) {
      showError(error)
      logout.disabled=false
    }
  }
  if ((route==='admin' && !admin) || (route==='student' && admin)) return text('h1','Access denied')
  if (workspace.matches(route)) return admin ? text('h1','Access denied') : workspace.open(route)
  if (route==='users') return admin ? list() : text('h1','Access denied')
  if (route==='edit') return form('Save profile', fields, async (data, version)=>{
    const updated=await api('profile','PATCH',data)
    if (version!==revision) return
    user.profile=updated
    location.hash='profile'
    status.textContent='Profile saved.'
  })
  if (route==='profile') {
    text('h1','Profile')
    const details=text('dl','')
    for (const [key,label] of Object.entries({...fields,email:'Email'})) {
      text('dt',label,details)
      text('dd',key==='email'?user.email:user.profile[key] || '—',details)
    }
    return link(screen,'Edit profile','edit')
  }
  if (admin) return adminDashboard()
  studentDashboard()
}

async function restore() {
  user=null
  screen.replaceChildren()
  nav.replaceChildren()
  status.textContent='Checking session…'
  try {
    user=await api('auth/me')
  } catch (error) {
    if (error.code!=='auth') {
      showError(error)
      text('button','Retry').onclick=restore
      return
    }
  }
  status.textContent=''
  render()
}

export {api, text, link, screen, status, showError, revision, render}
window.onhashchange=render
window.onpageshow=event=>{ if (event.persisted) restore() }
restore()
