// Codex streams started/updated/completed items. The same ID can occur
// many times and parallel calls need not finish in their original order.
export function codexEvents(history, progress = console.error) {
    const calls = new Map();
    let answer = '', failure = '';
    function consume(event) {
        const { item, type } = event;
        if (type === 'turn.failed') failure = event.error?.message || 'Codex turn failed';
        if (type === 'error') failure = event.message || failure;
        if (!item) return;
        const done = type === 'item.completed';
        if (item.type === 'reasoning' && done && item.text) progress('[summary] ' + item.text);
        if (item.type === 'agent_message' && done && item.phase !== 'commentary') answer = item.text;
        if (!['command_execution', 'mcp_tool_call', 'dynamic_tool_call', 'web_search'].includes(item.type)) return;
        let call = calls.get(item.id);
        if (!call) {
            const name = item.tool ?? (item.type === 'command_execution' ? 'shell' : item.type);
            const args = item.arguments ?? item.command ?? item.query ?? {};
            const tool = history?.start(name, args);
            const tag = tool ? tool.parent_id + '.' + tool.tool_id + ' ' : '';
            progress('[' + tag + name + '] ' + JSON.stringify(args));
            call = { tool };
            calls.set(item.id, call);
        }
        if (done && !call.done) {
            call.done = true;
            const output = item.aggregated_output ?? item.result ?? item.error ?? item.content_items ?? '';
            const status = item.exit_code ?? (item.status === 'failed' || item.error ? 1 : 0);
            history?.finish(call.tool, typeof output === 'string' ? output : JSON.stringify(output), status);
        }
    }
    return { consume, get answer() { return answer; }, get failure() { return failure; } };
}
