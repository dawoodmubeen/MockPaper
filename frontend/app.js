import {workspace, dashboard} from './workspace.js'
import {decorate} from './icons.js'

const screen = document.querySelector('section')
const status = document.querySelector('[role=status]')
const nav = document.querySelector('nav')
const fields = {display_name:'Display name', institution:'Institution', study_level:'Study level', bio:'Bio'}
let user, revision = 0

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
  if (error.fields?.length) status.textContent += ' '+error.fields.join(', ')
}

function text(tag, value, parent=screen) {
  const node = document.createElement(tag)
  node.textContent = value
  parent.append(node)
  return node
}

function link(parent, label, target) {
  const node=text('a', label, parent)
  node.href='#'+target
  const key=target.split('/')[0]
  if (parent===nav) {
    decorate(node,['student','admin'].includes(key)?'dashboard':key)
    if (key===location.hash.slice(1).split('/')[0]) node.setAttribute('aria-current','page')
  } else if (label.startsWith('Add ') || label==='Create exam' || label==='Upload PDF') {
    decorate(node,label==='Upload PDF'?'documents':'add')
    node.className='primary'
  } else if (label.startsWith('Edit ') || target==='edit') decorate(node,'edit')
  else if (label.includes('preview')) decorate(node,'preview')
  else if (label.startsWith('Back ')) decorate(node,'back')
  return node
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
  const hero=text('div','')
  hero.className='hero'
  const intro=text('div','',hero)
  const title=text('h1','Turn your notes into ',intro)
  text('span','practice papers.',title)
  text('p','Organize your subjects, upload PDFs and build an exam with your own questions and marking guides.',intro)
  const button = text('button','Continue with Google',intro)
  button.className='google'
  const logo=document.createElement('img')
  logo.src='/assets/google.svg'
  logo.alt=''
  button.prepend(logo)
  const illustration=document.createElement('img')
  illustration.src='/assets/paper.svg'
  illustration.alt=''
  illustration.className='illustration'
  hero.append(illustration)
  const features=text('div','')
  features.className='features'
  for (const [name,label,description] of [
    ['subjects','Organize subjects','Keep course materials together.'],
    ['documents','Upload PDFs','Extract text from notes and past papers.'],
    ['examinations','Build a paper','Set marks, add questions and preview.']
  ]) {
    const card=text('article','',features)
    decorate(text('h2',label,card),name)
    text('p',description,card)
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
  const header=text('div','')
  header.className='workspace-header'
  const greeting=text('div','',header)
  text('h1','Welcome, '+user.profile.display_name.split(/\s+/)[0],greeting)
  text('p','Student dashboard',greeting)
  const actions=text('div','',header)
  actions.className='toolbar'
  link(actions,'Add subject','subjects/new')
  dashboard(actions)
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
  screen.classList.remove('paper-preview')
  nav.replaceChildren()
  status.textContent=''
  const route = location.hash.slice(1) || 'dashboard'
  document.body.classList.toggle('guest',!user)
  screen.dataset.page=route.split('/')[0]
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
  const logout = decorate(text('button','Sign out',nav),'logout')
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
    details.className='profile-details'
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
