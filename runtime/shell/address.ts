// The address bar carries the address that works now (`boot.address`, sketch/prototype.py), so copying it shares what
// the owner chose. At the link level that is the address with its secret; at any other level a secret left from an old
// link is dropped. The rest of the query and the page in the hash stay.
import { replaceAddress } from '../shared/backCloses'

const KEY = 'key'

export function showAddress(address: string) {
	const url = new URL(location.href)
	const key = new URL(address, location.origin).searchParams.get(KEY)
	if (url.searchParams.get(KEY) === key) return
	if (key) url.searchParams.set(KEY, key)
	else url.searchParams.delete(KEY)
	replaceAddress(url)
}
