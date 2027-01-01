const paths = {
  dashboard:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  profile:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 8 0 0 1 16 0',
  users:'M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M3 21a7 7 0 0 1 14 0M17 5a4 4 0 0 1 0 7M19 15q3 2 3 6',
  subjects:'M3 4q5-2 9 1 4-3 9-1v16q-5-2-9 1-4-3-9-1zM12 5v16',
  documents:'M5 2h9l5 5v15H5zM14 2v6h5M8 12h8M8 16h6',
  examinations:'M9 5H5v16h14V5h-4M9 3h6v4H9zM8 12l2 2 5-5M8 17h8',
  logout:'M10 3H4v18h6M9 12h12m-5-5 5 5-5 5',
  add:'M12 4v16M4 12h16',
  edit:'M4 16 16 4l4 4L8 20H4zM13 7l4 4',
  delete:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  archive:'M3 4h18v5H3zM5 9v12h14V9M10 13h4',
  restore:'M4 10a8 8 0 1 1 2 8M4 4v6h6',
  check:'m4 12 5 5L20 6',
  preview:'M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  arrow:'M4 12h16m-6-6 6 6-6 6',
  back:'M20 12H4m6-6-6 6 6 6',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  up:'M12 20V4m-6 6 6-6 6 6',
  down:'M12 4v16m-6-6 6 6 6-6'
}

export function icon(name) {
  const ns='http://www.w3.org/2000/svg'
  const svg=document.createElementNS(ns,'svg')
  svg.setAttribute('viewBox','0 0 24 24')
  svg.setAttribute('aria-hidden','true')
  const path=document.createElementNS(ns,'path')
  path.setAttribute('d',paths[name])
  svg.append(path)
  return svg
}

export function decorate(node, name) {
  if (paths[name]) node.prepend(icon(name))
  return node
}
