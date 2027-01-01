import {api, text, link, screen, status, showError, revision, render} from './app.js'
import {decorate, icon} from './icons.js'

const labels = {subjects:'Subjects',documents:'Documents',examinations:'Examinations'}
const routes = {}
const kinds=['syllabus','past_paper','study_material']
const filters = {
  subjects:{status:['active','archived','all'],start:'date',end:'date'},
  documents:{subject_id:'subject',document_type:['',...kinds]},
  examinations:{subject_id:'subject',difficulty:['','easy','medium','hard'],status:['active','draft','ready','archived','all']}
}
const display = item => item.name || item.title

export function input(parent, name, title, type='text', value='') {
  const label=text('label',title,parent)
  const field=document.createElement(Array.isArray(type)?'select':type==='textarea'?'textarea':'input')
  if (Array.isArray(type)) {
    for (const option of type) {
      const label=option ? option[0].toUpperCase()+option.slice(1).replaceAll('_',' ') : 'All'
      text('option',label,field).value=option
    }
  } else if (type!=='textarea') field.type=type
  field.name=name
  if (type!=='file') field.value=value ?? ''
  label.append(field)
  return field
}

export function action(parent, label, run) {
  const button=text('button',label,parent)
  const icons={'Delete':'delete','Delete question':'delete','Archive':'archive','Restore':'restore',
    'Restore draft':'restore','Validate':'check','Mark ready':'check','Move up':'up','Move down':'down',
    'Next page':'arrow','First page':'back'}
  decorate(button,icons[label])
  if (label.startsWith('Delete')) button.className='danger'
  if (label==='Mark ready') button.className='primary'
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
  const button=decorate(text('button','Save',form),'check')
  button.type='submit'
  button.hidden=true
  form.onsubmit=event=>{
    event.preventDefault()
    execute(button,()=>submit(new FormData(form)))
  }
  return form
}

export function finish(form) {
  const submit=form.querySelector('button[type=submit]')
  form.append(submit)
  submit.hidden=false
}

export function go(route, message='') {
  if (location.hash==='#'+route) {
    render()
    if (message) status.textContent=message
    return
  }
  if (message) window.addEventListener('hashchange',()=>{status.textContent=message},{once:true})
  location.hash=route
}

const displayDate = value => new Date(value).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})
const humanize = value => value[0].toUpperCase()+value.slice(1).replaceAll('_',' ')

function recordCard(parent,name,item) {
  const path=name+'/'+item.id
  const card=text('article','',parent)
  card.className='record-card '+name
  const top=text('div','',card)
  top.className='record-top'
  const tile=text('span','',top)
  tile.className='icon-tile'
  tile.append(icon(name))
  const state=item.status || item.document_type
  const badge=text('span',humanize(state),top)
  badge.className='badge '+state
  const title=link(card,display(item),path)
  title.className='record-title'
  const details=name==='subjects'?[item.code,displayDate(item.created_at)]:
    name==='documents'?[item.page_count+' '+(item.page_count===1?'page':'pages'),displayDate(item.created_at)]:
    [humanize(item.difficulty),item.duration+' min',item.total_marks+' marks']
  text('p',details.filter(Boolean).join(' · '),card)
  if (item.description) text('p',item.description,card).className='summary'
  const footer=text('div','',card)
  footer.className='record-footer'
  const open=link(footer,name==='subjects'?'Open subject':name==='documents'?'View document':item.status==='draft'?'Continue draft':'View paper',path)
  open.append(icon('arrow'))
  if (name==='subjects' && item.status==='active') {
    const upload=link(footer,'Upload PDF','documents/new/'+item.id)
    upload.className='quick-upload'
  }
}

function items(parent,name,rows) {
  if (!rows.length) {
    const empty=text('div','',parent)
    empty.className='empty-state'
    empty.append(icon(name))
    text('p','No '+name+' found.',empty)
    return
  }
  const grid=text('div','',parent)
  grid.className='records'
  for (const item of rows) recordCard(grid,name,item)
}

function sectionTitle(parent,title,destination) {
  const bar=text('div','',parent)
  bar.className='section-title'
  text('h2',title,bar)
  if (destination) link(bar,'View all',destination).append(icon('arrow'))
}

export async function dashboard(actions) {
  const version=revision
  status.textContent='Loading workspace…'
  try {
    const stats=await api('dashboard')
    if (version!==revision) return
    status.textContent=''
    const hasSubjects=stats.active_subjects.count>0
    if (hasSubjects) {
      link(actions,'Upload PDF','documents/new').className='secondary'
      link(actions,'Create exam','examinations/new')
      actions.firstElementChild.className='secondary'
    }
    const grid=text('div','')
    grid.className='metrics'
    for (const [key,title,name,target] of [
      ['active_subjects','Active subjects','subjects','subjects'],
      ['documents','Documents','documents','documents'],
      ['drafts','Draft exams','examinations','examinations/draft'],
      ['ready','Ready exams','check','examinations/ready']
    ]) {
      const card=link(grid,'',target)
      card.className='metric '+key
      const tile=text('span','',card)
      tile.className='icon-tile'
      tile.append(icon(name))
      const details=text('div','',card)
      text('strong',String(stats[key].count),details)
      text('span',title,details)
      card.append(icon('arrow'))
    }
    sectionTitle(screen,'Recent subjects','subjects')
    if (hasSubjects) items(screen,'subjects',stats.active_subjects.recent)
    else {
      const empty=text('article','')
      empty.className='welcome-card'
      text('h2','Start with a subject',empty)
      text('p','Create a subject to organize your PDFs and practice papers.',empty)
      link(empty,'Add subject','subjects/new')
    }
    const recent=[...stats.drafts.recent,...stats.ready.recent]
      .sort((a,b)=>b.created_at.localeCompare(a.created_at)).slice(0,3)
    if (recent.length) {
      sectionTitle(screen,'Recent examinations','examinations')
      items(screen,'examinations',recent)
    }
    if (stats.documents.count) {
      sectionTitle(screen,'Recent documents','documents')
      items(screen,'documents',stats.documents.recent)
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
  const more=action(form,'More subjects',async()=>load())
  more.hidden=true
  async function load() {
    const page=await api('subjects?status=all'+(cursor?'&cursor='+encodeURIComponent(cursor):''))
    for (const item of page.items) text('option',item.name,select).value=item.id
    cursor=page.next_cursor
    more.hidden=!cursor
  }
  await load()
  if (value && !Array.from(select.options).some(o=>o.value===value)) {
    const subject=await api('subjects/'+encodeURIComponent(value))
    text('option',subject.name,select).value=value
  }
  select.value=value
  return select
}

async function listing(name, initialStatus, subjectId) {
  const header=text('div','')
  header.className='workspace-header'
  text('h1',labels[name],header)
  link(header,{subjects:'Add subject',documents:'Upload PDF',examinations:'Create exam'}[name],name+'/new')
  const form=text('form','')
  form.className='filters'
  const query=input(form,'q','Search','search')
  query.placeholder='At least 3 characters'
  query.maxLength=100
  for (const [key,type] of Object.entries(filters[name])) {
    if (key==='subject_id') {
      const picker=await subjectPicker(form,subjectId)
      picker.required=false
      picker.options[0].textContent='All subjects'
    } else {
      const label=key[0].toUpperCase()+key.slice(1).replaceAll('_',' ')
      const value=key==='status' && initialStatus ? initialStatus : Array.isArray(type)?type[0]:''
      input(form,key,label,type,value)
    }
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
  const panels=text('div','')
  panels.className='subject-panels'
  for (const name of ['documents','examinations']) {
    const panel=text('article','',panels)
    decorate(text('h2',labels[name],panel),name)
    const rows=item[name].items
    if (rows.length) {
      const list=text('ul','',panel)
      for (const row of rows) link(text('li','',list),display(row),name+'/'+row.id)
    } else text('p',name==='documents'?'Upload a syllabus, notes or past paper.':'Set the marks and add your own questions.',panel)
    if (archive) link(panel,name==='documents'?'Upload PDF':'Create exam',name+'/new/'+item.id)
    if (item[name].next_cursor) link(panel,'View all',name+'/subject/'+item.id)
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
      const file=form.elements.file
      file.onchange=()=>{
        if (!form.elements.title.value && file.files.length) {
          form.elements.title.value=file.files[0].name.replace(/\.pdf$/i,'').slice(0,160)
        }
      }
      await subjectPicker(form,mode)
      form.querySelector('button[type=submit]').lastChild.textContent='Upload PDF'
    }
    return finish(form)
  }
  text('h1',item.title)
  text('p',item.filename+' · '+item.page_count+' pages · '+item.file_size+' bytes')
  text('p',item.document_type+' · '+item.extraction_status)
  link(screen,'View subject','subjects/'+item.subject_id)
  link(screen,'Create exam','examinations/new/'+item.subject_id+'/'+item.id)
  const preview=decorate(text('a','Preview PDF'),'preview')
  preview.href='/api/'+path+'/file'
  preview.target='_blank'
  preview.rel='noopener'
  const download=decorate(text('a','Download'),'download')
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
  form.querySelector('button[type=submit]').lastChild.textContent='Replace PDF'
}

const numbers={duration:'Duration (minutes)',total_marks:'Total marks',mcq_count:'MCQs',short_count:'Short questions',long_count:'Long questions'}
const types=['mcq','short','long']

function number(form,key,label,value,min=0,max=1000) {
  const field=input(form,key,label,'number',value)
  field.min=min
  field.max=max
  field.required=true
  return field
}

async function sources(form,subject,selected=[]) {
  const group=text('fieldset','',form)
  text('legend','Source documents',group)
  let version=0
  async function load() {
    const request=++version
    group.replaceChildren()
    text('legend','Source documents',group)
    if (!subject.value) return
    let cursor
    const more=action(group,'More documents',async()=>append())
    more.hidden=true
    async function append() {
      const page=await api('documents?subject_id='+encodeURIComponent(subject.value)+(cursor?'&cursor='+encodeURIComponent(cursor):''))
      if (request!==version) return
      for (const doc of page.items) {
        const check=input(group,'source_ids',doc.title,'checkbox',doc.id)
        check.checked=selected.includes(doc.id)
      }
      if (!page.items.length) text('p','No documents for this subject.',group)
      cursor=page.next_cursor
      more.hidden=!cursor
    }
    await append()
  }
  subject.onchange=()=>load().catch(showError)
  await load()
}

async function configure(item,path,subjectId,docId) {
  const form=editor(item?'Edit examination':'Configure examination',async data=>{
    const payload=Object.fromEntries(data)
    for (const key of Object.keys(numbers)) payload[key]=Number(payload[key])
    payload.source_ids=data.getAll('source_ids')
    const saved=await api(item?path:'examinations',item?'PATCH':'POST',payload)
    go('examinations/'+saved.id,'Draft saved.')
  })
  form.className='exam-form'
  const subject=await subjectPicker(form,item?.subject_id || subjectId)
  input(form,'title','Title','text',item?.title).required=true
  input(form,'instructions','Instructions','textarea',item?.instructions)
  input(form,'difficulty','Difficulty',['easy','medium','hard'],item?.difficulty || 'medium')
  for (const [key,label] of Object.entries(numbers)) {
    const count=key.endsWith('_count')
    number(form,key,label,item?.[key] ?? (count?0:60),count?0:1,count?15:key==='duration'?300:1000)
  }
  const summary=text('p','',form)
  summary.className='count-hint'
  function updateCounts() {
    const count=types.reduce((total,type)=>total+Number(form.elements[type+'_count'].value),0)
    summary.textContent=count+' of 15 questions · '+form.elements.total_marks.value+' marks'
    form.elements.mcq_count.setCustomValidity(count<1 || count>15?'Choose between 1 and 15 questions.':'')
  }
  form.oninput=updateCounts
  updateCounts()
  await sources(form,subject,item?.source_ids || (docId?[docId]:[]))
  form.querySelector('button[type=submit]').lastChild.textContent=item?'Save changes':'Save draft'
  finish(form)
}

async function questionEditor(exam,path,item) {
  const form=editor(item?'Edit question':'Add question',async data=>{
    const payload=Object.fromEntries(data)
    payload.marks=Number(payload.marks)
    payload.page=payload.page?Number(payload.page):null
    payload.source_id=payload.source_id || null
    if (payload.type==='mcq') {
      const options=data.getAll('option')
      payload.correct=options.slice(0,Number(payload.correct)).filter(o=>o.trim()).length
      payload.options=options.filter(o=>o.trim())
      delete payload.option
    }
    await api(path+'/questions'+(item?'/'+item.id:''),item?'PATCH':'POST',payload)
    go(path,'Question saved. Paper is a draft.')
  })
  const type=input(form,'type','Question type',types,item?.type || types.find(t=>exam[t+'_count']>0) || 'mcq')
  input(form,'topic','Topic','text',item?.topic).required=true
  input(form,'text','Question','textarea',item?.text).required=true
  number(form,'marks','Marks',item?.marks || 1,1)
  const marking=text('fieldset','',form)
  marking.className='marking'
  const draw=()=>{
    marking.replaceChildren()
    if (type.value==='mcq') {
      for (let i=0;i<4;i++) {
        const option=input(marking,'option','Option '+(i+1),'text',item?.options[i])
        option.required=i<2
        const radio=input(marking,'correct','Correct option '+(i+1),'radio',i)
        radio.required=true
        radio.checked=item?.correct===i
        option.oninput=()=>{radio.disabled=!option.value.trim()}
        radio.disabled=!option.value.trim()
      }
    } else {
      input(marking,'expected_answer','Expected answer','textarea',item?.expected_answer).required=true
      input(marking,'rubric','Marking rubric','textarea',item?.rubric).required=true
    }
  }
  type.onchange=draw
  draw()
  const source=input(form,'source_id','Source document',[])
  text('option','None',source).value=''
  const docs=await api('documents?subject_id='+encodeURIComponent(exam.subject_id))
  for (const doc of docs.items) text('option',doc.title,source).value=doc.id
  source.value=item?.source_id || ''
  const page=number(form,'page','Source page (optional)',item?.page || '',1,40)
  page.required=false
  finish(form)
}

function preview(exam,rows) {
  text('h1','Author preview')
  text('h2',exam.title)
  text('p',exam.duration+' minutes · '+exam.total_marks+' marks')
  text('p',exam.instructions)
  for (const row of rows) {
    text('h3',row.position+'. '+row.text+' ('+row.marks+(row.marks===1?' mark':' marks')+')')
    if (!row.options.length) {
      const lines=text('div','')
      lines.className='answer-lines'
      for (let i=0;i<(row.type==='short'?3:6);i++) text('div','',lines)
      continue
    }
    const list=text('ol','')
    list.type='A'
    for (const option of row.options) text('li',option,list)
  }
  const download=decorate(text('a','Download PDF'),'download')
  download.href='/api/examinations/'+exam.id+'/print.pdf'
  download.className='pdf-download'
  action(screen,'Print paper',()=>window.print())
}

routes.examinations=async (item,mode,questionId)=>{
  const path='examinations/'+item?.id
  if (!item || mode==='edit') return configure(item,path,mode,questionId)
  if (mode==='question' && !questionId) return questionEditor(item,path)
  const version=revision
  const rows=await api(path+'/questions')
  if (version!==revision) return
  if (mode==='preview') {
    screen.classList.add('paper-preview')
    return preview(item,rows)
  }
  if (mode==='question') {
    const question=rows.find(row=>row.id===questionId)
    if (questionId && !question) return text('h1','Question unavailable')
    return questionEditor(item,path,question)
  }
  text('h1',item.title)
  text('p',item.status+' · '+item.difficulty+' · '+item.duration+' minutes · '+item.total_marks+' marks')
  text('p',item.instructions)
  const progress=text('div','')
  progress.className='progress-grid'
  const totals=types.map(type=>[type==='mcq'?'MCQs':humanize(type)+' questions',rows.filter(r=>r.type===type).length,item[type+'_count']])
  totals.push(['Marks',rows.reduce((total,r)=>total+r.marks,0),item.total_marks])
  for (const [label,count,goal] of totals) {
    const card=text('article','',progress)
    text('p',label,card)
    text('strong',count+' / '+goal,card)
    if (goal>0) {
      const bar=text('progress','',card)
      bar.max=goal
      bar.value=count
      bar.setAttribute('aria-label',label)
    }
    if (count>goal) text('p','Over target',card).className='over-target'
  }
  link(screen,'Author preview',path+'/preview')
  const archived=item.status==='archived'
  action(screen,archived?'Restore draft':'Archive',async()=>{
    await api(path+'/status','POST',{status:archived?'draft':'archived'})
    go(path)
  })
  remove(path,'examinations')
  if (!archived) {
    link(screen,'Edit configuration',path+'/edit')
    link(screen,'Add question',path+'/question')
    action(screen,'Validate',async()=>{
      const result=await api(path+'/validate','POST')
      return result.errors.join(' ') || 'All checks passed.'
    })
    if (item.status!=='ready') action(screen,'Mark ready',async()=>{
      await api(path+'/ready','POST')
      go(path,'Paper ready.')
    })
  }
  sectionTitle(screen,'Questions')
  if (!rows.length) text('p','Add your first question to start building this paper.')
  for (const [index,row] of rows.entries()) {
    const card=text('article','')
    text('h3',row.position+'. '+row.text,card)
    text('p',row.topic+' · '+(row.type==='mcq'?'MCQ':humanize(row.type))+' · '+row.marks+(row.marks===1?' mark':' marks'),card)
    if (row.type==='mcq') {
      for (const [i,option] of row.options.entries()) text('p',option+(i===row.correct?' ✓':''),card)
    } else {
      text('p','Expected answer: '+row.expected_answer,card)
      text('p','Rubric: '+row.rubric,card)
    }
    if (archived) continue
    link(card,'Edit question',path+'/question/'+row.id)
    for (const step of [-1,1]) {
      if (!rows[index+step]) continue
      action(card,step<0?'Move up':'Move down',async()=>{
        const ids=rows.map(r=>r.id)
        ;[ids[index],ids[index+step]]=[ids[index+step],ids[index]]
        await api(path+'/question-order','PUT',{ids})
        go(path)
      })
    }
    action(card,'Delete question',async()=>{
      if (!confirm('Delete this question?')) return
      await api(path+'/questions/'+row.id,'DELETE')
      go(path)
    })
  }
}

export const workspace={
  names:Object.keys(routes),
  matches:route=>Object.hasOwn(routes,route.split('/')[0]),
  async open(route) {
    const [name,id,mode,questionId]=route.split('/')
    const version=revision
    try {
      if (id==='subject' && name!=='subjects') return await listing(name,null,mode)
      if (!id || (name==='examinations' && ['draft','ready'].includes(id))) return await listing(name,id)
      status.textContent='Loading…'
      const item=id==='new'?null:await api(name+'/'+encodeURIComponent(id))
      if (version!==revision) return
      status.textContent=''
      if (item || id==='new') {
        const back=id==='new' && mode ? 'subjects/'+mode : item && mode ? name+'/'+id : name
        link(screen,'Back to '+(id==='new' && mode?'subject':item && mode?'details':name),back).className='back-link'
      }
      await routes[name](item,mode,questionId)
    } catch (error) {
      if (version===revision) showError(error)
    }
  }
}
