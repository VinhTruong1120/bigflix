import { describe, expect, it } from 'vitest';
import { formatDuration, formatBytes, formatMs, formatMB, formatRate, formatInt } from '../lib/format';

describe('dashboard number formatting', () => {
  const cases = [
    [formatDuration, [[0,'0 giây'],[42,'42 giây'],[59.9,'59 giây'],[60,'1 phút 0 giây'],[351,'5 phút 51 giây'],[3600,'1 giờ 0 phút'],[3700,'1 giờ 1 phút'],[-60,'-1 phút 0 giây'],[3600000000,'1.000.000 giờ 0 phút']]],
    [formatBytes, [[0,'0 B'],[1023,'1023.0 B'],[1024,'1.0 KB'],[430352626,'410.4 MB'],[80967884800,'75.4 GB'],[-1024,'-1.0 KB'],[1024**8,'1.0 YB']]],
    [formatMs, [[0,'0 ms'],[850.4,'850 ms'],[999,'999 ms'],[1000,'1.0 s'],[2900,'2.9 s'],[-1000,'-1.0 s'],[1e12,'1000000000.0 s']]],
    [formatMB, [[0,'0.0 MB'],[1.095789909,'1.1 MB'],[434.3999996,'434.4 MB'],[-1.25,'-1.3 MB'],[1e12,'1000000000000.0 MB']]],
    [formatRate, [[0,'0.0'],[1.25,'1.3'],[-1.25,'-1.3'],[1e12,'1000000000000.0']]],
    [formatInt, [[0,'0'],[1234567,'1.234.567'],[-1234,'-1.234'],[1.6,'2'],[1e15,'1.000.000.000.000.000']]],
  ] as const;
  for (const [format, values] of cases) {
    describe(format.name, () => {
      for (const [input, output] of values) it(`${input} → ${output}`, () => expect(format(input)).toBe(output));
      for (const input of [NaN, Infinity, -Infinity, null, undefined]) it(`missing ${input}`, () => expect(format(input)).toBe('—'));
    });
  }
});
