const screen = document.querySelector('section')
const status = document.querySelector('[role=status]')
const nav = document.querySelector('nav')
const fields = {display_name:'Display name', institution:'Institution', study_level:'Study level', bio:'Bio'}
let user, destination, revision = 0

async function api(path, method='GET', data) {
  const response = await fetch('/api/'+path, {
    method, headers:{'X-MockPaper':'1','Content-Type':'application/json'},
    body:JSON.stringify(data)
  })
  const result = await response.json()
  if (!response.ok) {
    if (result.code==='auth' && user && path!=='auth/login') {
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
    input.required = !['bio','institution','study_level'].includes(key)
    input.maxLength = {institution:160, study_level:80, bio:500, email:254, password:256, confirmation:256}[key] || 128
    if (key==='email') input.type = 'email'
    if (['password','confirmation'].includes(key)) {
      input.type = 'password'
      input.minLength = 8
      input.autocomplete = title==='Sign in' ? 'current-password' : 'new-password'
    }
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
      if (error.code==='profile_pending') location.hash='login'
      showError(error)
    } finally {
      button.disabled = false
    }
  }
}

function auth(register) {
  const labels = {email:'Email', password:'Password (8–256 characters)'}
  form(register ? 'Register' : 'Sign in', register ? {name:'Full name', ...labels, confirmation:'Confirm password'} : labels,
    async (data, version) => {
      const result = await api('auth/'+(register?'register':'login'), 'POST', data)
      if (version!==revision) return restore()
      if (register) {
        location.hash='login'
        status.textContent=result.message
      } else {
        user=result
        location.hash=destination || 'dashboard'
        destination=null
      }
    })
  link(screen, register?'Sign in':'Create an account', register?'login':'register')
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

function render() {
  revision++
  screen.replaceChildren()
  nav.replaceChildren()
  const route = location.hash.slice(1) || 'dashboard'
  if (!['dashboard','profile','edit','users','login','register'].includes(route)) return text('h1','Page not found')
  if (!user) {
    if (!['login','register'].includes(route)) {
      destination=route
      location.hash='login'
      return
    }
    return auth(route==='register')
  }
  const admin = user.role==='admin'
  link(nav,'Dashboard','dashboard')
  link(nav,'Profile','profile')
  if (admin) link(nav,'Users','users')
  const logout = text('button','Sign out',nav)
  logout.onclick = async () => {
    logout.disabled=true
    try {
      await api('auth/logout','POST')
      user=null
      destination=null
      location.hash='login'
      render()
      status.textContent='Signed out.'
    } catch (error) {
      showError(error)
      logout.disabled=false
    }
  }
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
  text('h1',admin?'Admin dashboard':'Student dashboard')
  text('p','Welcome, '+user.profile.display_name)
  if (admin) link(screen,'View application users','users')
  else {
    link(screen,'Complete your profile','edit')
    text('h2','Coming in Sprint 2')
    for (const name of ['Subjects','Documents','Examinations']) text('p',name)
  }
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

window.onhashchange=render
window.onpageshow=event=>{ if (event.persisted) restore() }
restore()
