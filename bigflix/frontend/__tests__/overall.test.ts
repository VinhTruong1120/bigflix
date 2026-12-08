import {expect,it} from 'vitest';
import {overall} from '../components/pipelineModel';
it('maps overall states to status tokens',()=>{expect(overall('ok')).toBe('var(--status-ok)');expect(overall('degraded')).toBe('var(--accent-amber)');expect(overall('down')).toBe('var(--status-warn-text)');});
