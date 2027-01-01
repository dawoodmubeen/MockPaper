import {api, text, link, screen, status, showError, revision, render} from './app.js'

const labels = {subjects:'Subjects',documents:'Documents',examinations:'Examinations'}
const routes = {}
const filters = {
  subjects: {status: ['active', 'archived', 'all'], start: 'date', end: 'date'},
  documents: {document_type: ['all', 'syllabus', 'past_paper', 'study_material'], extraction_status: ['all', 'extracted', 'failed']},
  examinations: {difficulty: ['all', 'easy', 'medium', 'hard'], status: ['all', 'draft', 'ready', 'archived']},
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
  if (!rows.length) {
    const empty=text('div','No '+name+' found.',parent)
    empty.className='empty-state'
    return empty
  }
  const list=text('ul','',parent)
  for (const item of rows) {
    const row=text('li','',list)
    link(row,display(item),name+'/'+item.id)
    if (item.status) {
      const b=text('span',item.status,row)
      b.className='badge'
    }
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
    grid.className='stat-grid'
    for (const [key,title,name] of [['active_subjects','Active subjects','subjects'],['documents','Uploaded documents','documents'],['drafts','Draft examinations','examinations'],['ready','Ready examinations','examinations']]) {
      const card=text('article','',grid)
      card.className='stat-card'
      text('h3',title,card)
      const num=text('div',String(stats[key].count),card)
      num.className='stat-number'
      link(card,'View all '+title.toLowerCase(),name)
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
  const head=text('div','')
  head.className='page-head'
  text('h1',labels[name],head)
  const addBtn=text('a','+ Add '+name.slice(0,-1),head)
  addBtn.href='#'+name+'/new'
  addBtn.className='btn'

  const form=text('form','')
  form.className='filter-bar'
  input(form,'q','Search (3+ chars)').maxLength=100
  for (const [key,type] of Object.entries(filters[name])) {
    if (key==='subject_id') {
      const picker=await subjectPicker(form)
      picker.required=false
      picker.options[0].textContent='All subjects'
    } else input(form,key,key.replaceAll('_',' '),type,Array.isArray(type)?type[0]:'')
  }
  const clearBtn=text('button','Clear filters',form)
  clearBtn.type='button'
  clearBtn.className='outline'
  clearBtn.onclick=()=>{
    form.reset()
    load()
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
  const btn=action(screen,'Delete',async()=>{
    if (!confirm('Permanently delete this record?')) return
    await api(path,'DELETE')
    go(back,'Deleted.')
  })
  btn.className='danger'
}

async function documentScreen(item, mode) {
  screen.replaceChildren()
  if (!item) {
    text('h1', 'Upload document')
    const subs = await api('subjects?status=active')
    if (!subs.items.length) {
      text('p', 'Create an active subject first before uploading a PDF.')
      link(screen, 'New subject', 'subjects/new')
      return
    }
    const form = document.createElement('form')
    screen.append(form)
    const subSel = document.createElement('select')
    subSel.name = 'subject_id'
    for (const s of subs.items) {
      const opt = text('option', s.name, subSel)
      opt.value = s.id
    }
    text('label', 'Subject', form).append(subSel)
    const titleInp = document.createElement('input')
    titleInp.name = 'title'
    titleInp.required = true
    titleInp.maxLength = 160
    text('label', 'Document title', form).append(titleInp)
    const typeSel = document.createElement('select')
    typeSel.name = 'document_type'
    for (const t of ['syllabus', 'past_paper', 'study_material']) {
      const opt = text('option', t.replace('_', ' '), typeSel)
      opt.value = t
    }
    text('label', 'Document type', form).append(typeSel)
    const fileInp = document.createElement('input')
    fileInp.type = 'file'
    fileInp.name = 'file'
    fileInp.accept = 'application/pdf,.pdf'
    fileInp.required = true
    text('label', 'PDF file (max 10 MB, 100 pages)', form).append(fileInp)
    const btn = text('button', 'Upload & extract PDF', form)
    form.onsubmit = async e => {
      e.preventDefault()
      if (btn.disabled) return
      btn.disabled = true
      status.textContent = 'Uploading and extracting text…'
      try {
        const created = await api('documents', 'POST', new FormData(form))
        go('documents/' + encodeURIComponent(created.id), 'Document uploaded and extracted.')
      } catch (err) {
        showError(err)
      } finally {
        btn.disabled = false
      }
    }
    return
  }

  if (mode === 'edit') {
    text('h1', 'Edit document')
    const form = document.createElement('form')
    screen.append(form)
    const titleInp = document.createElement('input')
    titleInp.name = 'title'
    titleInp.required = true
    titleInp.maxLength = 160
    titleInp.value = item.title
    text('label', 'Title', form).append(titleInp)
    const typeSel = document.createElement('select')
    typeSel.name = 'document_type'
    for (const t of ['syllabus', 'past_paper', 'study_material']) {
      const opt = text('option', t.replace('_', ' '), typeSel)
      opt.value = t
      opt.selected = item.document_type === t
    }
    text('label', 'Document type', form).append(typeSel)
    const btn = text('button', 'Save changes', form)
    form.onsubmit = async e => {
      e.preventDefault()
      btn.disabled = true
      status.textContent = 'Saving…'
      try {
        await api('documents/' + encodeURIComponent(item.id), 'PATCH', Object.fromEntries(new FormData(form)))
        go('documents/' + encodeURIComponent(item.id), 'Document updated.')
      } catch (err) {
        showError(err)
      } finally {
        btn.disabled = false
      }
    }
    return
  }

  text('h1', item.title)
  text('p', `${item.document_type.replace('_', ' ')} · ${item.page_count} pages · ${Math.round((item.file_size || 0) / 1024)} KB · ${item.extraction_status}`)
  const row = text('div', '', screen)
  row.className = 'row'
  const previewLink = text('a', 'Preview / Download PDF', row)
  previewLink.href = '/api/documents/' + encodeURIComponent(item.id) + '/file'
  previewLink.target = '_blank'
  link(row, 'Edit metadata', 'documents/' + encodeURIComponent(item.id) + '/edit')
  action(row, 'Delete', async () => {
    if (!confirm('Permanently delete this document?')) return
    await api('documents/' + encodeURIComponent(item.id), 'DELETE')
    go('documents', 'Document deleted.')
  })

  const replaceForm = document.createElement('form')
  screen.append(replaceForm)
  const repInp = document.createElement('input')
  repInp.type = 'file'
  repInp.name = 'file'
  repInp.accept = 'application/pdf,.pdf'
  repInp.required = true
  text('label', 'Replace PDF file', replaceForm).append(repInp)
  const repBtn = text('button', 'Replace PDF', replaceForm)
  replaceForm.onsubmit = async e => {
    e.preventDefault()
    repBtn.disabled = true
    status.textContent = 'Replacing PDF…'
    try {
      await api('documents/' + encodeURIComponent(item.id) + '/file', 'PUT', new FormData(replaceForm))
      go('documents/' + encodeURIComponent(item.id), 'PDF replaced.')
    } catch (err) {
      showError(err)
    } finally {
      repBtn.disabled = false
    }
  }

  text('h2', 'Extracted Pages')
  for (const p of item.pages || []) {
    const card = text('article', '', screen)
    text('h3', `Page ${p.page_number} (Chunk ${p.chunk_number})`, card)
    text('p', p.text, card)
  }
}

async function examinationScreen(item, mode) {
  screen.replaceChildren()
  if (!item) {
    text('h1', 'New examination')
    const subs = await api('subjects?status=active')
    if (!subs.items.length) {
      text('p', 'Create an active subject first.')
      link(screen, 'New subject', 'subjects/new')
      return
    }
    const form = document.createElement('form')
    screen.append(form)
    const subSel = document.createElement('select')
    subSel.name = 'subject_id'
    for (const s of subs.items) {
      const opt = text('option', s.name, subSel)
      opt.value = s.id
    }
    text('label', 'Subject', form).append(subSel)
    for (const [name, label, type, val] of [
      ['title', 'Title', 'text', ''],
      ['instructions', 'Instructions', 'textarea', 'Answer all questions clearly.'],
      ['duration', 'Duration (minutes)', 'number', '60'],
      ['total_marks', 'Total marks', 'number', '20'],
      ['mcq_count', 'MCQ count', 'number', '2'],
      ['short_count', 'Short question count', 'number', '1'],
      ['long_count', 'Long question count', 'number', '1'],
    ]) {
      const el = document.createElement(type === 'textarea' ? 'textarea' : 'input')
      el.name = name
      if (type !== 'textarea') el.type = type
      el.value = val
      if (name !== 'instructions') el.required = true
      text('label', label, form).append(el)
    }
    const diffSel = document.createElement('select')
    diffSel.name = 'difficulty'
    for (const d of ['easy', 'medium', 'hard']) {
      const opt = text('option', d, diffSel)
      opt.value = d
    }
    text('label', 'Difficulty', form).append(diffSel)
    const btn = text('button', 'Create examination', form)
    form.onsubmit = async e => {
      e.preventDefault()
      btn.disabled = true
      status.textContent = 'Creating examination…'
      try {
        const raw = Object.fromEntries(new FormData(form))
        for (const k of ['duration', 'total_marks', 'mcq_count', 'short_count', 'long_count']) raw[k] = Number(raw[k])
        const created = await api('examinations', 'POST', raw)
        go('examinations/' + encodeURIComponent(created.id), 'Examination created.')
      } catch (err) {
        showError(err)
      } finally {
        btn.disabled = false
      }
    }
    return
  }

  text('h1', item.title)
  text('p', `${item.difficulty} · ${item.duration} min · ${item.total_marks} marks · Status: ${item.status}`)
  if (item.instructions) text('p', item.instructions)
  const row = text('div', '', screen)
  row.className = 'row'
  action(row, 'Validate paper', async () => {
    const res = await api('examinations/' + encodeURIComponent(item.id) + '/validate', 'POST')
    status.textContent = res.valid ? 'Paper is valid and ready!' : 'Validation errors: ' + res.errors.join(' ')
  })
  action(row, 'Mark ready', async () => {
    await api('examinations/' + encodeURIComponent(item.id) + '/ready', 'POST')
    go('examinations/' + encodeURIComponent(item.id), 'Examination marked ready.')
  })
  action(row, 'Delete', async () => {
    if (!confirm('Permanently delete this examination?')) return
    await api('examinations/' + encodeURIComponent(item.id), 'DELETE')
    go('examinations', 'Examination deleted.')
  })

  text('h2', `Questions (${(item.questions || []).length})`)
  for (const q of item.questions || []) {
    const card = text('article', '', screen)
    text('h3', `Q${q.position}. [${q.type.toUpperCase()}] ${q.topic} (${q.marks} marks)`, card)
    text('p', q.text, card)
    if (q.type === 'mcq') {
      const ul = text('ul', '', card)
      for (const o of q.options || []) {
        const isCorrect = q.marking?.correct_option_id === o.id
        text('li', o.text + (isCorrect ? ' ✓ (Correct)' : ''), ul)
      }
    } else if (q.marking) {
      text('p', 'Expected answer: ' + (q.marking.expected_answer || ''), card)
      text('p', 'Rubric: ' + (q.marking.rubric || ''), card)
    }
    action(card, 'Delete question', async () => {
      if (!confirm('Delete this question?')) return
      await api('examinations/' + encodeURIComponent(item.id) + '/questions/' + encodeURIComponent(q.id), 'DELETE')
      go('examinations/' + encodeURIComponent(item.id), 'Question deleted.')
    })
  }

  text('h2', 'Add Question')
  const qForm = document.createElement('form')
  screen.append(qForm)
  const qType = document.createElement('select')
  qType.name = 'type'
  for (const t of ['mcq', 'short', 'long']) {
    const opt = text('option', t.toUpperCase(), qType)
    opt.value = t
  }
  text('label', 'Question type', qForm).append(qType)
  const topicInp = document.createElement('input')
  topicInp.name = 'topic'
  topicInp.required = true
  text('label', 'Topic', qForm).append(topicInp)
  const qText = document.createElement('textarea')
  qText.name = 'text'
  qText.required = true
  text('label', 'Question text', qForm).append(qText)
  const marksInp = document.createElement('input')
  marksInp.type = 'number'
  marksInp.name = 'marks'
  marksInp.value = '5'
  marksInp.required = true
  text('label', 'Marks', qForm).append(marksInp)
  const optsInp = document.createElement('textarea')
  optsInp.name = 'options_raw'
  optsInp.placeholder = 'Option A (correct)\nOption B\nOption C\nOption D'
  text('label', 'MCQ Options (one per line; prefix or suffix "(correct)" on the right one)', qForm).append(optsInp)
  const expInp = document.createElement('textarea')
  expInp.name = 'expected_answer'
  text('label', 'Expected answer (for short/long)', qForm).append(expInp)
  const rubInp = document.createElement('textarea')
  rubInp.name = 'rubric'
  text('label', 'Marking rubric (for short/long)', qForm).append(rubInp)
  const qBtn = text('button', 'Add question', qForm)
  qForm.onsubmit = async e => {
    e.preventDefault()
    qBtn.disabled = true
    status.textContent = 'Adding question…'
    try {
      const fd = new FormData(qForm)
      const type = fd.get('type')
      const payload = {
        type,
        topic: fd.get('topic'),
        text: fd.get('text'),
        marks: Number(fd.get('marks')),
        expected_answer: fd.get('expected_answer') || '',
        rubric: fd.get('rubric') || '',
        options: [],
      }
      if (type === 'mcq') {
        payload.options = String(fd.get('options_raw') || '')
          .split('\n')
          .map(l => l.trim())
          .filter(Boolean)
          .map(l => ({
            text: l.replace(/\(correct\)/i, '').trim(),
            correct: /\(correct\)/i.test(l),
          }))
      }
      await api('examinations/' + encodeURIComponent(item.id) + '/questions', 'POST', payload)
      go('examinations/' + encodeURIComponent(item.id), 'Question added.')
    } catch (err) {
      showError(err)
    } finally {
      qBtn.disabled = false
    }
  }
}

routes.documents = documentScreen
routes.examinations = examinationScreen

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
