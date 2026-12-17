from html import escape
import json
from pathlib import Path

COPY = json.loads((Path(__file__).resolve().parents[1] / 'content/demo.json').read_text())

def section(language):
    title, heading, intro, name, email, phone, use, policy, submit, success, failure, bad_phone, bad_name, contact = map(escape, COPY[language])
    return f'''<section id="request-demo" aria-labelledby="demo-heading">
      <div><p class="eyebrow red">{title}</p><h2 id="demo-heading">{heading}</h2><p>{intro}</p></div>
      <form method="post" class="demo-request">
        <label>{name}<input name="full_name" required autocomplete="name" maxlength="120"/></label>
        <label>{email}<input name="email" type="email" required autocomplete="email" maxlength="254"/></label>
        <label>{phone}<input name="phone" type="tel" required autocomplete="tel" maxlength="32"/></label>
        <label class="demo-contact"><input type="checkbox" name="contact_confirmed" required/> <span>{contact}</span></label>
        <small>{use} <a href="/legal/privacy-policy.html">{policy}</a></small>
        <button class="btn btn-primary" type="submit" disabled>{submit}</button>
        <p role="status" tabindex="-1"></p>
        <span hidden class="success">{success}</span><span hidden class="failure">{failure}</span>
        <span hidden class="bad-phone">{bad_phone}</span><span hidden class="bad-name">{bad_name}</span>
      </form>
      <script defer src="/demo-request.js"></script>
    </section>'''
