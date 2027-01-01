import {api, text, link, screen, status, showError, revision, render} from './app.js'

const labels = {subjects:'Subjects',documents:'Documents',examinations:'Examinations'}
const routes = {}
const kinds=['syllabus','past_paper','study_material']
const filters = {
  subjects:{status:['active','archived','all'],start:'date',end:'date'},
  documents:{subject_id:'subject',document_type:['',...kinds]}
}
const display = item => item.name || item.title

export function input(parent, name, title, type='text', value='') {
  const label=text('label',title,parent)
  const field=document.createElement(Array.isArray(type)?'select':type==='textarea'?'textarea':'input')
  if (Array.isArray(type)) {
    for (const option of type) text('option',option || 'All',field).value=option
  } else if (type!=='textarea') field.type=type
  field.name=name
  if (type!=='file') field.value=value ?? ''
  label.append(field)
  return field
}

export function action(parent, label, run) {
  const button=text('button',label,parent)
  button.type='button'
  button.onclick=()=>execute(button,run)
  return button
}

async function execute(button, run) {
  if (button.disabled) return
  button.disabled=true
  status.textContent='Please wait…'
  const version=revision
  try {
    const result=await run()
    if (version===revision) status.textContent=result || ''
  } catch (error) {
    if (version===revision) showError(error)
  } finally {
    button.disabled=false
  }
}

export function editor(title, submit) {
  text('h1',title)
  const form=text('form','')
  const button=text('button','Save',form)
  form.onsubmit=event=>{
    event.preventDefault()
    execute(button,()=>submit(new FormData(form)))
  }
  return form
}

export function finish(form) {
  form.append(form.querySelector('button'))
}

export function go(route, message='') {
  if (location.hash==='#'+route) render()
  else location.hash=route
  if (message) {
    const notify=()=>{status.textContent=message}
    if (location.hash==='#'+route) setTimeout(notify,0)
  }
}

function items(parent,name,rows) {
  if (!rows.length) return text('p','No '+name+' found.',parent)
  const list=text('ul','',parent)
  for (const item of rows) {
    const row=text('li','',list)
    link(row,display(item),name+'/'+item.id)
    if (item.status) text('span',' · '+item.status,row)
  }
}

export async function dashboard() {
  const version=revision
  status.textContent='Loading workspace…'
  try {
    const stats=await api('dashboard')
    if (version!==revision) return
    status.textContent=''
    const grid=text('div','')
    grid.className='modules'
    for (const [key,title,name] of [['active_subjects','Active subjects','subjects'],['documents','Uploaded documents','documents'],['drafts','Draft examinations','examinations'],['ready','Ready examinations','examinations']]) {
      const card=text('article','',grid)
      link(card,stats[key].count+' '+title,name)
      items(card,name,stats[key].recent)
    }
  } catch (error) {
    if (version===revision) showError(error)
  }
}

export async function subjectPicker(form, value='') {
  const select=input(form,'subject_id','Subject',[])
  select.required=true
  text('option','Choose a subject',select).value=''
  let cursor
  do {
    const page=await api('subjects'+(cursor?'?cursor='+encodeURIComponent(cursor):''))
    for (const item of page.items) text('option',item.name,select).value=item.id
    cursor=page.next_cursor
  } while (cursor && select.options.length<101)
  select.value=value
  return select
}

async function listing(name) {
  text('h1',labels[name])
  link(screen,'Add '+name.slice(0,-1),name+'/new')
  const form=text('form','')
  input(form,'q','Search (at least 3 characters)').maxLength=100
  for (const [key,type] of Object.entries(filters[name])) {
    if (key==='subject_id') {
      const picker=await subjectPicker(form)
      picker.required=false
      picker.options[0].textContent='All subjects'
    } else input(form,key,key.replaceAll('_',' '),type,Array.isArray(type)?type[0]:'')
  }
  const results=text('div','')
  let request=0, timer
  const load=async cursor=>{
    const version=++request
    results.replaceChildren()
    text('p','Loading…',results)
    const query=new URLSearchParams()
    for (const [key,value] of new FormData(form)) if (value) query.set(key,value)
    if (cursor) query.set('cursor',cursor)
    try {
      const page=await api(name+'?'+query)
      if (request!==version || !results.isConnected) return
      results.replaceChildren()
      items(results,name,page.items)
      if (cursor) action(results,'First page',()=>load())
      if (page.next_cursor) action(results,'Next page',()=>load(page.next_cursor))
    } catch (error) {
      if (request===version && results.isConnected) {
        results.replaceChildren()
        showError(error)
      }
    }
  }
  form.onsubmit=event=>{event.preventDefault();load()}
  form.oninput=()=>{
    request++
    clearTimeout(timer)
    timer=setTimeout(()=>load(),300)
  }
  await load()
}

function subjectData(item) {
  return {name:item.name,code:item.code || '',description:item.description,status:item.status}
}

routes.subjects=async (item,mode)=>{
  if (!item || mode==='edit') {
    const form=editor(item?'Edit subject':'Add subject',async data=>{
      const saved=await api(item?'subjects/'+item.id:'subjects',item?'PATCH':'POST',
        {...Object.fromEntries(data),status:item?.status || 'active'})
      go('subjects/'+saved.id,'Subject saved.')
    })
    input(form,'name','Name','text',item?.name).required=true
    input(form,'code','Subject code','text',item?.code).maxLength=32
    input(form,'description','Description','textarea',item?.description).maxLength=1000
    return finish(form)
  }
  text('h1',item.name)
  text('p',[item.code,item.status].filter(Boolean).join(' · '))
  text('p',item.description)
  const path='subjects/'+item.id
  link(screen,'Edit subject',path+'/edit')
  const archive=item.status==='active'
  action(screen,archive?'Archive':'Restore',async()=>{
    await api(path,'PATCH',{...subjectData(item),status:archive?'archived':'active'})
    go(path)
  })
  remove(path,'subjects')
  for (const name of ['documents','examinations']) {
    text('h2',labels[name])
    items(screen,name,item[name].items)
    if (item[name].next_cursor) link(screen,'Browse all '+name,name)
  }
}

export function remove(path,back) {
  action(screen,'Delete',async()=>{
    if (!confirm('Permanently delete this record?')) return
    await api(path,'DELETE')
    go(back,'Deleted.')
  })
}

function pdfField(form) {
  const file=input(form,'file','Text-based PDF','file')
  file.accept='application/pdf'
  file.required=true
}

routes.documents=async (item,mode)=>{
  const path='documents/'+item?.id
  if (!item || mode==='edit') {
    const form=editor(item?'Edit document':'Upload document',async data=>{
      if (!item) status.textContent='Uploading and extracting text…'
      const saved=await api(item?path:'documents',item?'PATCH':'POST',item?Object.fromEntries(data):data)
      go('documents/'+saved.id,'Document saved.')
    })
    input(form,'title','Title','text',item?.title).required=true
    input(form,'document_type','Document type',kinds,item?.document_type || kinds[0])
    if (!item) {
      pdfField(form)
      await subjectPicker(form)
    }
    return finish(form)
  }
  text('h1',item.title)
  text('p',item.filename+' · '+item.page_count+' pages · '+item.file_size+' bytes')
  text('p',item.document_type+' · '+item.extraction_status)
  link(screen,'View subject','subjects/'+item.subject_id)
  const preview=text('a','Preview PDF')
  preview.href='/api/'+path+'/file'
  preview.target='_blank'
  preview.rel='noopener'
  const download=text('a','Download')
  download.href=preview.href+'?download=true'
  link(screen,'Edit document',path+'/edit')
  remove(path,'documents')
  const form=editor('Replace PDF',async data=>{
    status.textContent='Validating replacement…'
    await api(path+'/file','PUT',data)
    go(path,'PDF replaced.')
  })
  pdfField(form)
  finish(form)
}

export const workspace={
  names:Object.keys(routes),
  matches:route=>Object.hasOwn(routes,route.split('/')[0]),
  async open(route) {
    const [name,id,mode]=route.split('/')
    const version=revision
    try {
      if (!id) return await listing(name)
      status.textContent='Loading…'
      const item=id==='new'?null:await api(name+'/'+encodeURIComponent(id))
      if (version!==revision) return
      status.textContent=''
      await routes[name](item,mode)
    } catch (error) {
      if (version===revision) showError(error)
    }
  }
}
