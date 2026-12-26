// Verify public reference geometry without private state or external services.
const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')
const assert = require('node:assert/strict')
const crypto = require('node:crypto')
const root = path.resolve(__dirname,'..')
const read = name => fs.readFileSync(path.join(root, name))
const sha = data => crypto.createHash('sha256').update(data).digest('hex')
async function main(){
  const {prepare,faultRoute,routeById,routeAt,markerPoint,locate,onNetwork,example}=await import('../ui/citygeo.js')
  const projection=JSON.parse(read('data/city/projection.json'))
  const output={sources:{}, rows:[]}
  for(const source of ['ui/citygeo.js','ui/cityWorld.js','ui/cityatlas.js','ui/blindCustody.js','app/blind_judge.py','app/blind_room.py','app/blind_verify.py','tools/route_check.cjs'])output.sources[source]=sha(read(source))
  for(const mode of ['supply','drain']){
    const raw=read('data/city/'+mode+'.json.gz')
    const m=prepare(JSON.parse(zlib.gunzipSync(raw)),projection)
    const row={mode,sha256:sha(raw),total:m.links.length,connectors:0, tested:0,projected:0,clicks:0,peaks:0, outside:0,peakMarker:0}
    const record=pin=>({sites:[[pin.i,57,...pin.point.map(x=>Math.round(x*1e7))]]})
    for(const edge of m.links){
      if (!faultRoute(edge)){
        assert.equal(routeById(m,edge.i),null)
        assert(!onNetwork(m,record({i:edge.i,point:[edge.x,edge.y]})))
        row.connectors++
        continue
      }
      // Test a deliberately offset prediction against its own host (all links).
      const test=Object.freeze([edge.x+.00012,edge.y-.00019])
      const marker=markerPoint(m,edge.i,test)
      const span=locate(marker,m,[],edge.i).offset
      row.peakMarker=Math.max(row.peakMarker,span)
      assert(span<.02)
      assert.equal(test[0],edge.x+.00012)
      row.projected++
      if(edge.i%41)continue
      const pin=routeById(m,edge.i)
      if(!pin){row.outside++;continue}
      const world=record(pin)
      assert(onNetwork(m,world))
      assert(!onNetwork(m,{sites:[world.sites[0],world.sites[0]]}))
      const mismatch={sites:[[edge.i,57,1140011223,222221111]]}
      assert(!onNetwork(m,mismatch))
      const dist=locate(pin.point,m,[],edge.i).offset
      row.peaks=Math.max(row.peaks,dist)
      assert(dist<=.02)
      row.tested++
      const found=routeAt(pin.point,m,17.5,.41)
      assert(found&&onNetwork(m,record(found)),mode+' route missed: '+edge.id)
      row.clicks++
    }
    for(const pin of example(m))assert(onNetwork(m,record(pin)))
    assert.equal(routeAt([114.1698,22.2895],m,16,1),null)
    assert.equal(row.total,row.projected+row.connectors)
    assert(row.tested>1200)
    console.log(JSON.stringify(row))
    output.rows.push(row)
  }
  if(process.argv.includes('--reference'))fs.writeFileSync(path.join(root,'reports/adaptive/routes.json'),JSON.stringify(output,null,2)+'\n')
}
main().catch(e=>{console.error(e);process.exitCode=1})
