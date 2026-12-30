"""Before a command that puts a website online, make Claude Code ask the person, whatever the permission mode allows."""
import json, re, sys

SAFE_VERCEL = {'login', 'logout', 'whoami', 'ls', 'list', 'inspect', 'logs', 'help', 'teams', 'switch', 'dev', 'build', 'pull', 'link', 'init', 'curl', '--version', '-v', '--help', '-h'}
RUNNERS = {'npx', 'bunx', 'pnpm', 'yarn', 'npm', 'dlx', 'exec', 'x', 'sudo', 'time', 'command', 'env', 'cmd', '/c', '&'}


def publishes(command):
    for part in re.split(r'[;|\n()]|&&|&\s', command):
        w = [t.strip('"\'') for t in part.split()]
        while w and (w[0] in RUNNERS or w[0].startswith('-') or re.match(r'\w+=', w[0]) or w[0] == 'timeout' or re.fullmatch(r'\d+[smh]?', w[0])):
            w.pop(0)
        if not w:
            continue
        tool = re.sub(r'(?<=.)@[\w.\-]+$', '', re.split(r'[\\/]', w[0])[-1]).lower()
        tool = re.sub(r'\.(cmd|exe|ps1|js)$', '', tool)
        a = w[1:]
        plain = [t for t in a if not t.startswith('-')]
        if tool in ('vercel', 'vc') and not (a and a[0] in SAFE_VERCEL) and a[:2] not in (['project', 'ls'], ['env', 'ls'], ['domains', 'ls']):
            return True
        if tool in ('netlify', 'netlify-cli', 'ntl') and (plain[:1] in (['deploy'], ['sites:create']) or plain[:1] == ['api'] and re.match('update|create|restore', ''.join(plain[1:2]))):
            return True
        if tool in ('wrangler', 'firebase', 'firebase-tools') and any(re.match(r'(deploy|publish|hosting:channel:deploy)$', t) for t in plain):
            return True
        if tool == 'surge' and plain[:1] not in ([], ['login'], ['whoami'], ['list']):
            return True
        if tool == 'gh-pages' or tool == 'aws' and plain[:1] == ['s3'] and plain[1:2] in (['sync'], ['cp']):
            return True
    return False


if __name__ == '__main__':
    try:
        cmd = json.load(sys.stdin).get('tool_input', {}).get('command', '')
    except ValueError:
        sys.exit(0)
    if publishes(cmd):
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'ask',
              'permissionDecisionReason': 'House Studio: this command may put a website online or change who can open it. Have you looked at the page on this computer, and do you want it on a public link?'}}))
