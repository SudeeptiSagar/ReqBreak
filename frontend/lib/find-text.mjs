// Finds a sentence in the text of a page. Line breaks, hyphens and spacing differ between the two,
// so only letters and digits are compared. Answers [first character, how many], or null.
export function place(page, sentence) {
  const plain = text => { let out = ""; const at = []; for (let i = 0; i < text.length; i++) { const c = text[i].toLowerCase(); if (/[\p{L}\p{N}]/u.test(c)) for (const x of c) { out += x; at.push(i); } } return { out, at }; };
  const all = plain(page), want = plain(sentence).out;
  if (want.length < 4) return null;
  const span = (from, to) => [all.at[from], all.at[to - 1] - all.at[from] + 1];
  let n = all.out.indexOf(want);
  if (n >= 0) return span(n, n + want.length);
  // Something in between differs, such as a page footer. Look for the start and the end by themselves.
  for (let size = Math.min(48, want.length); size >= 14; size -= 6) {
    const first = all.out.indexOf(want.slice(0, size)); if (first < 0) continue;
    const end = want.slice(-size), last = all.out.indexOf(end, first), whole = last >= 0 && last + size - first < want.length * 2.2;
    return span(first, whole ? last + size : Math.min(all.out.length, first + want.length));
  }
  return null;
}
