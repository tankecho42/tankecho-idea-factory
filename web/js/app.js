// Auto-detect API: same-origin or localhost:30008
const API = window.location.port === '20008'
  ? 'http://localhost:30008'
  : window.location.origin;

const { createApp, ref, computed, onMounted, onUnmounted } = Vue;

createApp({
  setup() {
    const tab = ref('daily');
    const ideas = ref([]);
    const todayPicks = ref({ date: '', picks: [] });
    const favorites = ref([]);
    const selected = ref(null);
    const stats = ref({ total: 0, pushed: 0, favorites: 0, avg_score: 0 });
    const total = ref(0);
    const loading = ref(false);
    const search = ref('');
    const filter = ref({ status: '', sort: 'score', minScore: 0 });
    const showAdd = ref(false);
    const openDropdown = ref(null);
    const toast = ref(null);
    const newIdea = ref({ title: '', description: '', problem: '', solution: '', estimated_hours: null, source_url: '' });
    let searchTimer = null;

    async function api(path, opts = {}) {
      const r = await fetch(API + path, opts);
      if (!r.ok) throw new Error(await r.text());
      return r.json();
    }

    function showToast(msg, type = 'success') {
      toast.value = { msg, type };
      setTimeout(() => toast.value = null, 2500);
    }

    async function loadStats() {
      stats.value = await api('/api/ideas/stats');
    }

    async function loadIdeas() {
      loading.value = true;
      try {
        const p = new URLSearchParams();
        if (filter.value.status) p.set('status', filter.value.status);
        if (filter.value.minScore > 0) p.set('min_score', filter.value.minScore);
        if (search.value) p.set('search', search.value);
        if (filter.value.sort) p.set('sort', filter.value.sort);
        const data = await api('/api/ideas?' + p);
        ideas.value = data.ideas;
        total.value = data.total;
      } finally {
        loading.value = false;
      }
    }

    async function loadPicks() {
      todayPicks.value = await api('/api/picks/today');
    }

    async function loadFavorites() {
      const data = await api('/api/ideas?is_favorite=true&limit=100');
      favorites.value = data.ideas;
    }

    async function toggleFav(idea) {
      const data = await api(`/api/ideas/${idea.id}/favorite`, { method: 'POST' });
      idea.is_favorite = data.is_favorite ? 1 : 0;
      loadStats();
    }

    async function changeStatus(idea, status) {
      openDropdown.value = null;
      await api(`/api/ideas/${idea.id}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });
      idea.status = status;
      showToast(`状态已更新: ${statusLabel(status)}`);
      loadStats();
    }

    async function deleteIdea(idea) {
      openDropdown.value = null;
      if (!confirm(`确定删除「${idea.title}」？`)) return;
      await api(`/api/ideas/${idea.id}`, { method: 'DELETE' });
      ideas.value = ideas.value.filter(i => i.id !== idea.id);
      showToast('已删除');
      loadStats();
    }

    async function addIdea() {
      try {
        const d = newIdea.value;
        await api('/api/ideas', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: d.title, description: d.description,
            problem: d.problem || null, solution: d.solution || null,
            estimated_hours: d.estimated_hours || null,
            source_url: d.source_url || null,
            source_platform: '手动添加'
          })
        });
        newIdea.value = { title: '', description: '', problem: '', solution: '', estimated_hours: null, source_url: '' };
        showAdd.value = false;
        showToast('✅ Idea已添加');
        loadIdeas();
        loadStats();
      } catch (e) {
        showToast('添加失败: ' + e.message, 'error');
      }
    }

    function toggleDropdown(idea) {
      openDropdown.value = openDropdown.value === idea.id ? null : idea.id;
    }

    function debounceSearch() {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(loadIdeas, 300);
    }

    function scoreMap(idea) {
      const labels = { feasibility: '可行性', market_potential: '市场', competition: '竞争', tech_match: '匹配', innovation: '创新' };
      const map = {};
      for (const [k, v] of Object.entries(labels)) {
        if (idea[k]) map[v] = idea[k];
      }
      return map;
    }

    function statusLabel(s) {
      return { candidate: '候选', pushed: '已推送', doing: '开发中', done: '已完成', shelved: '搁置', abandoned: '废弃' }[s] || s;
    }

    function formatDate(s) {
      if (!s) return '';
      try {
        const d = new Date(s.replace(' ', 'T'));
        return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
      } catch { return s; }
    }

    // Close dropdown on click outside
    function handleClick(e) {
      if (openDropdown.value && !e.target.closest('.status-dropdown')) openDropdown.value = null;
    }

    onMounted(async () => {
      document.addEventListener('click', handleClick);
      await Promise.all([loadStats(), loadPicks()]);
    });
    onUnmounted(() => document.removeEventListener('click', handleClick));

    return {
      tab, ideas, todayPicks, favorites, selected, stats, total, loading,
      search, filter, showAdd, openDropdown, toast, newIdea,
      loadIdeas, loadPicks, loadFavorites, toggleFav, changeStatus, deleteIdea,
      addIdea, toggleDropdown, debounceSearch, scoreMap, statusLabel, formatDate
    };
  }
}).mount('#app');
