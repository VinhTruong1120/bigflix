import assert from 'node:assert/strict';
for(const path of ['/','/login','/register','/movies/8957','/dashboard']) {
  const response=await fetch(`http://localhost:3000${path}`);
  assert.equal(response.status,200,`${path} status`);
  const html=await response.text();
  assert.ok(html.includes('This product uses the TMDB API but is not endorsed or certified by TMDB.'),'TMDB footer');
  console.log(`PASS GET ${path}: HTTP ${response.status}, TMDB attribution present`);
}
const response=await fetch('http://localhost:8000/api/movies?limit=1');const catalog=await response.json();
assert.equal(catalog.total,5000);assert.equal(catalog.items.length,1);
console.log('PASS mock :8000: catalog.csv total=5000');
console.log('NOTE HTTP smoke only; no browser interaction asserted.');
