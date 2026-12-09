const { useEffect, useState, useCallback } = React;
const h = React.createElement;

const api = (path, opts) =>
  fetch('/api' + path, opts && opts.body ? {
    method: opts.method || 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(opts.body)
  } : opts).then(r => r.json());

function Card({ label, value }) {
  return h('div', { className: 'card' }, h('div', { className: 'k' }, label), h('div', { className: 'v' }, value));
}

function App() {
  const [students, setStudents] = useState([]);
  const [fees, setFees] = useState(null);
  const [att, setAtt] = useState(null);
  const [form, setForm] = useState({ name: '', grade: '', guardian_phone: '', fee_total: '' });
  const [pay, setPay] = useState({ student_id: '', amount: '' });
  const [msg, setMsg] = useState('');
  const today = new Date().toISOString().slice(0, 10);

  const load = useCallback(() => {
    api('/students').then(setStudents);
    api('/fees/summary').then(setFees);
    api('/attendance/summary?day=' + today).then(setAtt);
  }, [today]);

  useEffect(() => { load(); }, [load]);

  const addStudent = async (e) => {
    e.preventDefault();
    const r = await api('/students', { body: { ...form, fee_total: Number(form.fee_total || 0) } });
    if (r.error) return setMsg('Error: ' + r.error);
    setMsg('Added ' + r.name);
    setForm({ name: '', grade: '', guardian_phone: '', fee_total: '' });
    load();
  };

  const mark = async (id, status) => {
    await api('/attendance', { body: { student_id: id, status, day: today } });
    load();
  };

  const recordPayment = async (e) => {
    e.preventDefault();
    const r = await api('/fees/payment', { body: { student_id: Number(pay.student_id), amount: Number(pay.amount) } });
    if (r.error) return setMsg('Error: ' + r.error);
    setMsg('Payment recorded, due now ' + r.due);
    setPay({ student_id: '', amount: '' });
    load();
  };

  return h('div', null,
    h('header', null,
      h('h1', null, 'SchoolOS Lite'),
      h('p', { className: 'sub' }, 'Attendance and fee desk for one campus. React front end, Flask + SQLite API.')
    ),
    h('main', null,
      h('div', { className: 'cards' },
        h(Card, { label: 'Students', value: fees ? fees.students : '-' }),
        h(Card, { label: 'Billed', value: fees ? '₹' + fees.billed : '-' }),
        h(Card, { label: 'Collected', value: fees ? '₹' + fees.collected : '-' }),
        h(Card, { label: 'Due', value: fees ? '₹' + fees.due : '-' }),
        h(Card, { label: 'Attendance today', value: att ? att.attendance_rate + '%' : '-' })
      ),
      h('div', { className: 'panel' },
        h('h2', null, 'Students'),
        h('table', null,
          h('thead', null, h('tr', null,
            ['Name', 'Grade', 'Guardian', 'Fee due', 'Mark today'].map(x => h('th', { key: x }, x)))),
          h('tbody', null, students.map(s => h('tr', { key: s.id },
            h('td', null, s.name),
            h('td', null, s.grade),
            h('td', null, s.guardian_phone || '-'),
            h('td', { className: s.fee_total - s.fee_paid > 0 ? 'due' : 'paid' }, '₹' + (s.fee_total - s.fee_paid)),
            h('td', null,
              h('button', { onClick: () => mark(s.id, 'present') }, 'Present'),
              h('button', { onClick: () => mark(s.id, 'absent') }, 'Absent'),
              h('button', { onClick: () => mark(s.id, 'late') }, 'Late')
            )
          )))
        ),
        students.length === 0 ? h('p', { className: 'note' }, 'No students yet. Add one below.') : null
      ),
      h('div', { className: 'panel' },
        h('h2', null, 'Add student'),
        h('form', { className: 'row', onSubmit: addStudent },
          h('input', { placeholder: 'Name', value: form.name, onChange: e => setForm({ ...form, name: e.target.value }) }),
          h('input', { placeholder: 'Grade', value: form.grade, onChange: e => setForm({ ...form, grade: e.target.value }) }),
          h('input', { placeholder: 'Guardian phone', value: form.guardian_phone, onChange: e => setForm({ ...form, guardian_phone: e.target.value }) }),
          h('input', { placeholder: 'Annual fee', value: form.fee_total, onChange: e => setForm({ ...form, fee_total: e.target.value }) }),
          h('button', { className: 'primary', type: 'submit' }, 'Add student')
        )
      ),
      h('div', { className: 'panel' },
        h('h2', null, 'Record fee payment'),
        h('form', { className: 'row', onSubmit: recordPayment },
          h('select', { value: pay.student_id, onChange: e => setPay({ ...pay, student_id: e.target.value }) },
            h('option', { value: '' }, 'Select student'),
            students.map(s => h('option', { key: s.id, value: s.id }, s.name + ' (' + s.grade + ')'))
          ),
          h('input', { placeholder: 'Amount', value: pay.amount, onChange: e => setPay({ ...pay, amount: e.target.value }) }),
          h('button', { className: 'primary', type: 'submit' }, 'Record payment')
        ),
        msg ? h('p', { className: 'note' }, msg) : null
      )
    )
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(h(App));
