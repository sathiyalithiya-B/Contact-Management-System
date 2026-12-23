const form = document.getElementById('contactForm');
const contactList = document.getElementById('contactList');
const emptyState = document.getElementById('emptyState');
const searchInput = document.getElementById('searchInput');
const filterCategory = document.getElementById('filterCategory');
const toast = document.getElementById('toast');
const API_BASE = window.location.port === '8000' ? '' : 'http://127.0.0.1:8000';

let contacts = [];
let editingId = null;

async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {'Content-Type': 'application/json', ...(options.headers || {})}
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error('Backend is not running. Start it with "python server.py" and open http://127.0.0.1:8000.');
    }
    throw error;
  }
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Could not reach the ContactHub API. Start it with "python server.py" and open http://127.0.0.1:8000.');
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The server request failed.');
  return data;
}

async function loadContacts() {
  try {
    const data = await apiRequest('/api/contacts');
    contacts = data.contacts;
    renderContacts();
  } catch (error) {
    showToast(error.message);
  }
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove('show'), 2400);
}

function escapeHTML(value = '') {
  return String(value).replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function initials(name) {
  return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase();
}

function renderContacts() {
  const query = searchInput.value.trim().toLowerCase();
  const category = filterCategory.value;
  const filtered = contacts.filter(contact => {
    const matchesQuery = [contact.name, contact.phone]
      .some(value => (value || '').toLowerCase().includes(query));
    return matchesQuery && (category === 'All' || contact.category === category);
  });

  contactList.innerHTML = filtered.map(contact => `
    <tr>
      <td><div class="person-cell"><span class="person-avatar">${escapeHTML(initials(contact.name))}</span>${escapeHTML(contact.name)}</div></td>
      <td>${escapeHTML(contact.phone)}</td>
      <td><span class="category">${escapeHTML(contact.category)}</span></td>
      <td><div class="actions">
        <button class="action-btn edit-action" data-action="edit" data-id="${contact.id}">Edit</button>
        <button class="action-btn delete-action" data-action="delete" data-id="${contact.id}">Delete</button>
      </div></td>
    </tr>`).join('');

  emptyState.style.display = filtered.length ? 'none' : 'block';
  document.querySelector('.table-wrap table').style.display = filtered.length ? 'table' : 'none';
  document.getElementById('totalCount').textContent = contacts.length;
  document.getElementById('categoryCount').textContent = new Set(contacts.map(c => c.category).filter(Boolean)).size;
  document.getElementById('phoneCount').textContent = contacts.filter(c => c.phone).length;
  document.getElementById('listCount').textContent = filtered.length;
  document.getElementById('showingText').textContent = `Showing ${filtered.length} of ${contacts.length} contacts`;
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const name = document.getElementById('name').value.trim();
  const phone = document.getElementById('phone').value.trim();
  const category = document.getElementById('category').value;

  if (!name || !phone) {
    showToast('Please enter a name and phone number.');
    return;
  }
  if (!/^[+\d\s()-]{7,20}$/.test(phone)) {
    showToast('Please enter a valid phone number.');
    return;
  }
  try {
    if (editingId) {
      await apiRequest(`/api/contacts/${encodeURIComponent(editingId)}`, {
        method: 'PUT',
        body: JSON.stringify({name, phone, category})
      });
      showToast('Contact updated successfully.');
    } else {
      await apiRequest('/api/contacts', {
        method: 'POST',
        body: JSON.stringify({name, phone, category})
      });
      showToast('Contact added successfully.');
    }
    resetForm();
    await loadContacts();
  } catch (error) {
    showToast(error.message);
  }
});

contactList.addEventListener('click', async event => {
  const button = event.target.closest('button[data-action]');
  if (!button) return;
  const contact = contacts.find(item => item.id === button.dataset.id);
  if (!contact) return;

  if (button.dataset.action === 'edit') {
    editingId = contact.id;
    document.getElementById('name').value = contact.name;
    document.getElementById('phone').value = contact.phone;
    document.getElementById('category').value = contact.category;
    document.getElementById('formTitle').textContent = 'Edit Contact';
    document.getElementById('saveButton').textContent = 'Save Changes';
    document.getElementById('cancelButton').hidden = false;
    document.getElementById('name').focus();
    window.scrollTo({top: 0, behavior: 'smooth'});
  } else if (button.dataset.action === 'delete') {
    if (confirm(`Delete ${contact.name} from your contacts?`)) {
      try {
        await apiRequest(`/api/contacts/${encodeURIComponent(contact.id)}`, {method: 'DELETE'});
        if (editingId === contact.id) resetForm();
        await loadContacts();
        showToast('Contact deleted.');
      } catch (error) {
        showToast(error.message);
      }
    }
  }
});

function resetForm() {
  form.reset();
  editingId = null;
  document.getElementById('formTitle').textContent = 'Add New Contact';
  document.getElementById('saveButton').textContent = '＋ Add Contact';
  document.getElementById('cancelButton').hidden = true;
}

document.getElementById('cancelButton').addEventListener('click', resetForm);
searchInput.addEventListener('input', renderContacts);
filterCategory.addEventListener('change', renderContacts);

document.getElementById('clearAllButton').addEventListener('click', async () => {
  if (!contacts.length) {
    showToast('There are no contacts to clear.');
    return;
  }
  if (confirm('Are you sure you want to delete all contacts? This cannot be undone.')) {
    try {
      await apiRequest('/api/contacts', {method: 'DELETE'});
      resetForm();
      await loadContacts();
      showToast('All contacts cleared.');
    } catch (error) {
      showToast(error.message);
    }
  }
});

loadContacts();
