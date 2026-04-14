const API = 'http://localhost:30008';

const { createApp, ref, computed, onMounted } = Vue;

createApp({
  setup() {
    const tab = ref('daily');
    const ideas = ref([]);
    const pushed = ref([]);
    const favorites = ref([]);
    const selected = ref(null);
    const stats = ref({ total: 0, pushed: 0, favorites: 0, avg_score: 0 });
    const filter = ref({ status: '', minScore: 0 });

    async function fetchJSON(url) {
      const r = await fetch(url);
      return r.json();
    }

    async function loadStats() {
      stats.value = await fetchJSON(API + '/api/ideas/stats');
    }

    async function loadIdeas() {
      const params = new URLSearchParams();
      if (filter.value.status) params.set('status', filter.value.status);
      if (filter.value.minScore > 0) params.set('min_score', filter.value.minScore);
      const data = await fetchJSON(API + '/api/ideas?' + params);
      ideas.value = data.ideas;
    }

    async function loadPushed() {
      const data = await fetchJSON(API + '/api/ideas?status=pushed&limit=10');
      pushed.value = data.ideas;
    }

    async function loadFavorites() {
      const data = await fetchJSON(API + '/api/ideas?is_favorite=true&limit=50');
      favorites.value = data.ideas;
    }

    async function toggleFav(idea) {
      const r = await fetch(API + `/api/ideas/${idea.id}/favorite`, { method: 'POST' });
      const data = await r.json();
      idea.is_favorite = data.is_favorite;
      loadFavorites();
      loadStats();
    }

    function scoreMap(idea) {
      const labels = {
        feasibility: '可行性',
        market_potential: '市场',
        competition: '竞争',
        tech_match: '匹配',
        innovation: '创新'
      };
      const map = {};
      for (const [k, v] of Object.entries(labels)) {
        if (idea[k]) map[v] = idea[k];
      }
      return map;
    }

    function statusLabel(s) {
      return { candidate: '候选', pushed: '已推送', doing: '开发中', shelved: '搁置' }[s] || s;
    }

    function formatDate(s) {
      if (!s) return '';
      try {
        const d = new Date(s.replace(' ', 'T'));
        return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
      } catch { return s; }
    }

    onMounted(async () => {
      await Promise.all([loadStats(), loadIdeas(), loadPushed(), loadFavorites()]);
    });

    return { tab, ideas, pushed, favorites, selected, stats, filter, loadIdeas, toggleFav, scoreMap, statusLabel, formatDate };
  }
}).mount('#app');
