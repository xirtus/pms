// Each lattice row compares takes of just one consonant/vowel pair. Keep
// their stable IDs and within-pair order intact, including tied candidates.
export function unitLibrary(voice, index, load) {
  const available = new Map()
  async function part(key, folder) {
    const path = 'banks/' + folder + '/' + voice + '/' + key + '.unit'
    if (available.has(path)) return available.get(path)
    const block = await load(path)
    const head = new DataView(block.buffer, block.byteOffset, 16)
    if (new TextDecoder().decode(block.subarray(0, 8)) !== 'AIRJOIN1' ||
        head.getUint32(8, true) !== index) throw Error('Wrong singer in ' + key)
    const count = head.getUint32(12, true)
    let offset = 16
    for (let i = 0; i < count; i++) {
      const unit = new DataView(block.buffer, block.byteOffset + offset, 20)
      offset += 20 + 2 * unit.getUint32(12, true) + 8 * unit.getUint32(16, true)
    }
    if (offset !== block.length || count < 1) throw Error('Damaged syllable ' + key)
    const result = {block, count}
    available.set(path, result)
    return result
  }
  return async (score, lower = []) => {
    const additions = new Set()
    const keys = score.trim().split('\n').map(line => {
      const [c, v, midi] = line.trim().split(/\s+/)
      if (!/^[a-z]{1,2}$/.test(c) || !/^[a-z]{2}$/.test(v)) throw Error('Invalid syllable')
      // First exercise block spans MIDI 48–52. The selector accepts ±3.
      if (+midi <= 55 && lower.includes(c + '-' + v)) additions.add(c + '-' + v)
      return c + '-' + v
    })
    const blocks = await Promise.all([...new Set(keys)].map(k => part(k, 'parts'))
      .concat([...additions].map(k => part(k, 'lower'))))
    const size = blocks.reduce((n, v) => n + v.block.length - 16, 16)
    const count = blocks.reduce((n, v) => n + v.count, 0)
    const data = new Uint8Array(size)
    data.set(blocks[0].block.subarray(0, 16))
    new DataView(data.buffer).setUint32(12, count, true)
    let offset = 16
    for (const {block} of blocks) {
      data.set(block.subarray(16), offset)
      offset += block.length - 16
    }
    return data
  }
}

export async function dedicatedModel(voice, index, registry, load) {
  const row = registry[voice]
  if (row?.index !== index) throw Error('Singer index mismatch')
  const model = await load('banks/seq/'+voice+'.voxseq')
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', model))
  const hex = [...hash].map(v => v.toString(16).padStart(2,'0')).join('')
  if (hex !== row.model || model.length !== 358972) throw Error('Invalid singer model')
  return model
}
