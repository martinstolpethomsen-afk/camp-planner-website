(() => {
  const form = document.querySelector('.demo-request');
  if (!form) return;
  const production = ['camp-planner.online', 'www.camp-planner.online'].includes(location.hostname);
  const [project, key] = production
    ? ['idkndbmvhagqbtxewjuh', 'sb_publishable_hIgcvFHROvHD1LXu6b5scg_IYZZI1od']
    : ['gkkifkexbuaeqgbdygtb', 'sb_publishable_RiXI3RfBbXf60xN6HdZ_8Q_sa8uArAS'];
  const {full_name: name, email, phone, contact_confirmed: contact} = form.elements;
  const button = form.querySelector('button');
  const status = form.querySelector('[role=status]');
  const copy = selector => form.querySelector(selector).textContent;
  button.disabled = false;
  form.addEventListener('input', event => event.target.setCustomValidity(''));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    const number = phone.value.trim();
    const digits = number.replace(/\D/g, '');
    name.setCustomValidity(name.value.trim() ? '' : copy('.bad-name'));
    phone.setCustomValidity(/^\+?[0-9 ().-]+$/.test(number) && digits.length >= 7 && digits.length <= 15 ? '' : copy('.bad-phone'));
    if (!form.reportValidity() || !contact.checked) return;
    status.textContent = '';
    button.disabled = true;
    try {
      const response = await fetch('https://' + project + '.supabase.co/rest/v1/rpc/request_demo', {
        method: 'POST', headers: {apikey: key, 'Content-Type': 'application/json'},
        body: JSON.stringify({p_name: name.value.trim(), p_email: email.value.trim(), p_phone: number, p_contact_confirmed: contact.checked}),
        signal: AbortSignal.timeout(15000)
      });
      if (!response.ok || await response.json() !== true) throw new Error();
      form.reset();
      status.textContent = copy('.success');
      for (const item of form.querySelectorAll('label,small,button')) item.hidden = true;
    } catch {
      button.disabled = false;
      status.textContent = copy('.failure');
    }
    status.focus();
  });
})();
