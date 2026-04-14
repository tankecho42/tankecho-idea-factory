// Auto-detect API
const API = window.location.port === '20008' ? 'http://localhost:30008' : window.location.origin;

const { createApp, ref, computed, onMounted, onUnmounted } = Vue;

// ============ IdeaCard Component ============
const IdeaCard = {
  props: ['idea', 'rank', 'rankStyle'],
  emits: ['fav', 'status', 'delete'],
  template: `
    <div class="idea-card" :class="[idea.status, {pushed: rank}]">
      <div class="card-header" @click="$emit('click')">
        <span v-if="rank" class="rank" :class="{gradient: rankStyle==='gradient'}">#{{rank}}</span>
        <span v-else class="status-dot" :class="idea.status"></span>
        <h3>{{idea.title}}</h3>
        <button class="fav-btn" @click.stop="$emit('fav')">{{idea.is_favorite ? '⭐' : '☆'}}</button>
        <span class="score" v-if="idea.total_score">{{idea.total_score.toFixed(1)}}</span>
      </div>
      <div @click="$emit('click')">
        <p class="desc">{{idea.description}}</p>
        <!-- Mini score bars -->
        <div class="mini-scores" v-if="idea.feasibility">
          <div class="mini-bar" v-for="s in miniScores(idea)" :key="s.label" :title="s.label+': '+s.value+'/5'">
            <div class="mini-fill" :style="{width: s.value*20+'%', background: s.color}"></div>
          </div>
        </div>
        <div class="tags" v-if="idea.estimated_hours || idea.source_platform || parsedTags(idea.tags).length">
          <span v-if="idea.estimated_hours" class="tag">⏱ {{idea.estimated_hours}}h</span>
          <span v-if="idea.source_platform" class="tag tag-source">{{idea.source_platform}}</span>
          <span class="tag tag-tag" v-for="t in parsedTags(idea.tags).slice(0,4)" :key="t">{{t}}</span>
        </div>
      </div>
      <div class="card-footer" v-if="!rank">
        <span class="date">{{formatDate(idea.created_at)}}</span>
        <div class="card-actions">
          <span class="status-label" :class="idea.status">{{statusLabel(idea.status)}}</span>
          <div class="status-dropdown">
            <button class="action-btn" @click.stop="open=!open">⋯</button>
            <div class="dropdown-menu" v-if="open">
              <button @click.stop="emitStatus('candidate')">📋 候选</button>
              <button @click.stop="emitStatus('pushed')">📤 推送</button>
              <button @click.stop="emitStatus('doing')">🔨 开发中</button>
              <button @click.stop="emitStatus('done')">✅ 完成</button>
              <button @click.stop="emitStatus('shelved')">📦 搁置</button>
              <hr>
              <button @click.stop="$emit('delete')" class="danger">🗑 删除</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
  setup(props, { emit }) {
    const open = ref(false);
    const emitStatus = (s) => { open.value = false; emit('status', s); };
    const parsedTags = (tags) => { try { return JSON.parse(tags || '[]'); } catch { return []; } };
    const statusLabel = (s) => ({ candidate:'候选', pushed:'已推送', doing:'开发中', done:'已完成', shelved:'搁置' }[s] || s);
    const formatDate = (s) => { if (!s) return ''; try { const d = new Date(s.replace(' ','T')); return d.toLocaleDateString('zh-CN',{month:'short',day:'numeric'}); } catch { return s; } };
    const miniScores = (idea) => {
      const dims = [
        { key:'feasibility', label:'可行性', color:'var(--green)' },
        { key:'market_potential', label:'市场', color:'var(--accent)' },
        { key:'competition', label:'竞争', color:'var(--yellow)' },
        { key:'tech_match', label:'匹配', color:'var(--blue)' },
        { key:'innovation', label:'创新', color:'var(--accent2)' },
      ];
      return dims.filter(d => idea[d.key]).map(d => ({ label:d.label, value:idea[d.key], color:d.color }));
    };
    return { open, emitStatus, parsedTags, statusLabel, formatDate, miniScores };
  }
};

// ============ EmptyState Component ============
const EmptyState = {
  props: ['icon', 'title', 'sub'],
  template: `
    <div class="empty-state">
      <div class="empty-icon">{{icon}}</div>
      <p>{{title}}</p>
      <p class="sub" v-if="sub">{{sub}}</p>
    </div>
  `
};

// ============ Toast Component ============
const Toast = {
  props: ['msg', 'type'],
  template: `<div class="toast" :class="type">{{msg}}</div>`
};

// ============ App ============
createApp({
  components: { IdeaCard, EmptyState, Toast },
  setup() {
    const tab = ref('daily');
    const ideas = ref([]);
    const todayPicks = ref({ date: '', picks: [] });
    const favorites = ref([]);
    const selected = ref(null);
    const stats = ref({ total:0, pushed:0, favorites:0, avg_score:0, doing:0 });
    const total = ref(0);
    const loading = ref(false);
    const search = ref('');
    const filter = ref({ status:'', sort:'score', minScore:0, tag:'' });
    const showAdd = ref(false);
    const showExport = ref(false);
    const toast = ref(null);
    const newIdea = ref({ title:'', description:'', problem:'', solution:'', estimated_hours:null, source_url:'', tags:[], tagInput:'' });
    const allTags = ref([]);
    const history = ref([]);
    const analytics = ref({});
    let searchTimer = null;

    const api = async (path, opts = {}) => {
      const r = await fetch(API + path, opts);
      if (!r.ok) throw new Error(await r.text());
      return r.json();
    };

    const showToast = (msg, type='success') => { toast.value = { msg, type }; setTimeout(() => toast.value = null, 2500); };

    const loadStats = async () => { stats.value = await api('/api/ideas/stats'); };

    const loadIdeas = async () => {
      loading.value = true;
      try {
        const p = new URLSearchParams();
        if (filter.value.status) p.set('status', filter.value.status);
        if (filter.value.minScore > 0) p.set('min_score', filter.value.minScore);
        if (search.value) p.set('search', search.value);
        if (filter.value.sort) p.set('sort', filter.value.sort);
        // tag filter via search (simple approach)
        if (filter.value.tag) { if (!search.value) { p.set('search', filter.value.tag); } }
        const data = await api('/api/ideas?' + p);
        ideas.value = data.ideas;
        total.value = data.total;
      } finally { loading.value = false; }
    };

    const loadPicks = async () => { todayPicks.value = await api('/api/picks/today'); };
    const loadFavorites = async () => { const d = await api('/api/ideas?is_favorite=true&limit=100'); favorites.value = d.ideas; };
    const loadTags = async () => { allTags.value = (await api('/api/tags')).tags; };
    const loadHistory = async () => { history.value = (await api('/api/history?days=30')).history; };
    const loadAnalytics = async () => { analytics.value = await api('/api/analytics/weekly'); await loadTags(); };

    const toggleFav = async (idea) => {
      const d = await api(`/api/ideas/${idea.id}/favorite`, { method:'POST' });
      idea.is_favorite = d.is_favorite ? 1 : 0;
      loadStats();
      showToast(d.is_favorite ? '⭐ 已收藏' : '取消收藏');
    };

    const changeStatus = async (idea, status) => {
      await api(`/api/ideas/${idea.id}/status`, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({status}) });
      idea.status = status;
      showToast(`→ ${statusLabel(status)}`);
      loadStats();
    };

    const deleteIdea = async (idea) => {
      if (!confirm(`删除「${idea.title}」？`)) return;
      await api(`/api/ideas/${idea.id}`, { method:'DELETE' });
      ideas.value = ideas.value.filter(i => i.id !== idea.id);
      favorites.value = favorites.value.filter(i => i.id !== idea.id);
      showToast('已删除');
      loadStats();
    };

    const openAdd = () => { newIdea.value = { title:'', description:'', problem:'', solution:'', estimated_hours:null, source_url:'', tags:[], tagInput:'' }; showAdd.value = true; };
    const addTag = () => {
      const t = newIdea.value.tagInput.trim();
      if (t && !newIdea.value.tags.includes(t)) { newIdea.value.tags.push(t); newIdea.value.tagInput = ''; }
    };

    const addIdea = async () => {
      try {
        await api('/api/ideas', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({
          ...newIdea.value, source_platform: newIdea.value.source_url ? '手动添加' : null
        }) });
        showAdd.value = false;
        showToast('✅ 已添加');
        loadIdeas(); loadStats(); loadTags();
      } catch (e) { showToast('添加失败', 'error'); }
    };

    const toggleTagFilter = (tag) => {
      filter.value.tag = filter.value.tag === tag ? '' : tag;
      loadIdeas();
    };

    const debounceSearch = () => { clearTimeout(searchTimer); searchTimer = setTimeout(loadIdeas, 300); };

    const doExport = async (fmt) => {
      const url = fmt === 'json' ? '/api/export/json' : '/api/export/csv';
      const data = await api(url);
      if (fmt === 'json') {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'ideas.json'; a.click();
      } else {
        const blob = new Blob([data], { type: 'text/csv' });
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'ideas.csv'; a.click();
      }
      showExport.value = false;
      showToast('已下载');
    };

    const parsedTags = (tags) => { try { return JSON.parse(tags || '[]'); } catch { return []; } };
    const statusLabel = (s) => ({ candidate:'候选', pushed:'已推送', doing:'开发中', done:'已完成', shelved:'搁置', abandoned:'废弃' }[s] || s);
    const formatDate = (s) => { if (!s) return ''; try { const d = new Date(s.replace(' ','T')); return d.toLocaleDateString('zh-CN',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}); } catch { return s; } };
    const formatPickDate = (s) => { if (!s) return ''; try { const d = new Date(s); return d.toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'short'}); } catch { return s; } };
    const scoreDims = [
      { key:'feasibility', label:'技术可行性' },
      { key:'market_potential', label:'市场潜力' },
      { key:'competition', label:'竞争程度' },
      { key:'tech_match', label:'技术匹配' },
      { key:'innovation', label:'创新度' },
    ];

    const copyPicks = () => {
      const text = todayPicks.value.picks.map((p,i) =>
        `${i+1}. ${p.title} (${p.total_score?.toFixed(1)}/5)\n   ${p.description}`
      ).join('\n\n');
      navigator.clipboard.writeText(text).then(() => showToast('已复制到剪贴板'));
    };

    const rateIdea = async (idea) => {
      const d = await api(`/api/ideas/${idea.id}/rate`, {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({
          feasibility: idea.feasibility, market_potential: idea.market_potential,
          competition: idea.competition, tech_match: idea.tech_match, innovation: idea.innovation
        })
      });
      idea.total_score = d.total_score;
      showToast(`评分已更新: ${d.total_score?.toFixed(1)}`);
      loadStats();
    };

    const maxScoreCount = computed(() => Math.max(...(analytics.value.score_distribution||[]).map(d=>d.count), 1));
    const maxWeekly = computed(() => Math.max(...(analytics.value.weekly||[]).map(w=>w.count), 1));

    // Close dropdowns on outside click
    const handleClick = (e) => { if (!e.target.closest('.status-dropdown')) { /* handled inside component */ } };

    onMounted(async () => {
      document.addEventListener('click', handleClick);
      await Promise.all([loadStats(), loadPicks(), loadTags()]);
    });

    return {
      tab, ideas, todayPicks, favorites, selected, stats, total, loading,
      search, filter, showAdd, showExport, toast, newIdea, allTags, history, analytics,
      maxScoreCount, maxWeekly,
      loadIdeas, loadPicks, loadFavorites, loadTags, loadHistory, loadAnalytics,
      toggleFav, changeStatus, deleteIdea, openAdd, addTag, addIdea, toggleTagFilter,
      debounceSearch, doExport, parsedTags, statusLabel, formatDate, formatPickDate,
      rateIdea, scoreDims, copyPicks
    };
  }
}).mount('#app');
