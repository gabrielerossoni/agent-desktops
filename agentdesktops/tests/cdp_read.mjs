import fs from 'node:fs';
const [profile, expression] = process.argv.slice(2);
const port = fs.readFileSync(profile + '/DevToolsActivePort', 'utf8').split('\n')[0];
const pages = await (await fetch('http://127.0.0.1:' + port + '/json')).json();
const page = pages.find(page => page.type === 'page' && page.url.includes('browser-fixture.html'));
if (!page) throw new Error('Owned fixture page is unavailable');
const socket = new WebSocket(page.webSocketDebuggerUrl);
const deadline = setTimeout(() => { socket.close(); process.exitCode = 1; }, 8000);
socket.onopen = () => socket.send(JSON.stringify({id: 1, method: 'Runtime.evaluate', params: {expression, returnByValue: true}}));
socket.onmessage = event => {
  const result = JSON.parse(event.data);
  if (result.id !== 1) return;
  if (result.error || result.result.exceptionDetails) throw new Error(JSON.stringify(result));
  console.log(JSON.stringify(result.result.result.value));
  clearTimeout(deadline);
  socket.close();
};
