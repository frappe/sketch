// The address of a page on an option or a state, or on none of that key, as the Runtime writes it (variants/state.ts mirrorParam).
export function linkTo(path: string, param: 'v' | 's', key: string, option = '') {
  const [at, query = ''] = path.split('?')
  const all = new URLSearchParams(query)
  all.set(param, [...(all.get(param)?.split(',') ?? []).filter((p) => p && !p.startsWith(`${key}.`)), ...(option ? [`${key}.${option}`] : [])].join(','))
  if (!all.get(param)) all.delete(param)
  return `${at}${all.size ? '?' : ''}${all.toString().replace(/%2F/gi, '/').replace(/%2C/gi, ',').replace(/%40/g, '@')}`
}
