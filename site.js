(() => {
  const STORAGE_ITEMS = 'deal-finder-demo-items-v1'
  const STORAGE_FAVORITES = 'deal-finder-demo-favorites-v1'
  const numberFormat = new Intl.NumberFormat('ru-RU')
  const categoryLabels = { tech: 'ТЕХНИКА', home: 'ДОМ', fashion: 'ОДЕЖДА' }
  const categoryEmojis = { tech: '📱', home: '🪑', fashion: '🧥' }
  const safeTones = new Set(['lilac', 'blue', 'amber', 'pink', 'green', 'orange'])

  const demoItems = [
    { id: 'demo-iphone', title: 'iPhone 14 Pro, 128 ГБ', category: 'tech', brand: 'Apple', price: 54900, reference: 67000, emoji: '📱', tone: 'lilac', condition: 'Отличное', region: 'Москва', rating: 91, risk: 'Низкий', description: 'Демонстрационная карточка смартфона. Условные характеристики, цены и оценка нужны только для примера интерфейса.' },
    { id: 'demo-headphones', title: 'Наушники с шумоподавлением', category: 'tech', brand: 'Аудио', price: 18900, reference: 26900, emoji: '🎧', tone: 'blue', condition: 'Хорошее', region: 'Санкт-Петербург', rating: 87, risk: 'Низкий', description: 'Иллюстративный пример сравнения похожих наушников. Это не реальное объявление и не рыночная аналитика.' },
    { id: 'demo-camera', title: 'Камера для путешествий', category: 'tech', brand: 'Фото', price: 48900, reference: 61900, emoji: '📷', tone: 'amber', condition: 'Хорошее', region: 'Казань', rating: 86, risk: 'Средний', description: 'В карточке показаны вымышленные данные. На реальном каталоге сравнение зависит от точности характеристик и количества аналогов.' },
    { id: 'demo-chair', title: 'Кресло для домашнего офиса', category: 'home', brand: 'Мебель', price: 12400, reference: 16900, emoji: '🪑', tone: 'green', condition: 'Отличное', region: 'Екатеринбург', rating: 82, risk: 'Низкий', description: 'Пример категории «Дом». Значения не относятся к конкретному продавцу или актуальному предложению.' },
    { id: 'demo-jacket', title: 'Куртка утеплённая, размер M', category: 'fashion', brand: 'Одежда', price: 7900, reference: 11900, emoji: '🧥', tone: 'pink', condition: 'Хорошее', region: 'Новосибирск', rating: 79, risk: 'Средний', description: 'Пример того, как в демо отображается одежда. При реальной оценке важны бренд, модель, размер и состояние.' },
    { id: 'demo-console', title: 'Игровая консоль, комплект', category: 'tech', brand: 'Игры', price: 28900, reference: 35900, emoji: '🎮', tone: 'orange', condition: 'Хорошее', region: 'Нижний Новгород', rating: 84, risk: 'Низкий', description: 'Вымышленный пример карточки с условным ценовым ориентиром и демонстрационным рейтингом.' },
  ]

  const byId = (id) => document.getElementById(id)
  const searchInput = byId('search-input')
  const priceInput = byId('max-price')
  const sortSelect = byId('sort-select')
  const grid = byId('results-grid')
  const countText = byId('results-count')
  const emptyState = byId('empty-state')
  const favoriteFilter = byId('favorite-filter')
  const detailDialog = byId('detail-dialog')
  const addDialog = byId('add-dialog')
  const connectDialog = byId('connect-dialog')

  function readStoredArray(key) {
    try {
      const value = JSON.parse(localStorage.getItem(key) || '[]')
      return Array.isArray(value) ? value : []
    } catch {
      return []
    }
  }

  const localItems = readStoredArray(STORAGE_ITEMS).filter((item) =>
    item && typeof item.id === 'string' && typeof item.title === 'string' &&
    Number.isFinite(Number(item.price)) && Number.isFinite(Number(item.reference))
  )
  let items = [...demoItems, ...localItems]
  let favorites = new Set(readStoredArray(STORAGE_FAVORITES).filter((id) => typeof id === 'string'))
  let selectedCategory = 'all'
  let onlyFavorites = false
  let searchTerm = ''
  let maxPrice = ''

  function saveLocalItems() {
    try { localStorage.setItem(STORAGE_ITEMS, JSON.stringify(items.filter((item) => item.local))) } catch { /* local storage is optional */ }
  }

  function saveFavorites() {
    try { localStorage.setItem(STORAGE_FAVORITES, JSON.stringify([...favorites])) } catch { /* local storage is optional */ }
  }

  function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, (character) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    })[character])
  }

  function money(value) {
    return `${numberFormat.format(Math.round(Number(value) || 0))} ₽`
  }

  function savings(item) {
    const price = Number(item.price) || 0
    const reference = Number(item.reference) || 0
    return reference > 0 ? Math.round(((reference - price) / reference) * 100) : 0
  }

  function discountLabel(item) {
    const percent = savings(item)
    return percent > 0 ? `−${percent}% к ориентиру` : 'без скидки к ориентиру'
  }

  function itemArt(item, extraClass = '') {
    const tone = safeTones.has(item.tone) ? item.tone : 'green'
    const emoji = escapeHTML(item.emoji || categoryEmojis[item.category] || '📦')
    return `<div class="card-art tone-${tone} ${extraClass}" aria-hidden="true"><span class="product-glyph">${emoji}</span></div>`
  }

  function renderCard(item) {
    const percent = savings(item)
    const isFavorite = favorites.has(item.id)
    const score = item.rating != null && Number.isFinite(Number(item.rating)) ? Math.max(0, Math.min(100, Number(item.rating))) : null
    const risk = item.risk || 'Не оценивался'
    const riskClass = risk === 'Низкий' ? '' : risk === 'Средний' ? 'risk-medium' : 'risk-none'
    return `<article class="deal-card" data-item-id="${escapeHTML(item.id)}">
      <div class="card-media-wrap">
        ${itemArt(item)}
        <span class="card-category">${escapeHTML(categoryLabels[item.category] || 'ПРИМЕР')}</span>
        <button class="card-favorite ${isFavorite ? 'is-favorite' : ''}" type="button" data-favorite="${escapeHTML(item.id)}" aria-label="${isFavorite ? 'Убрать из избранного' : 'Добавить в избранное'}" aria-pressed="${isFavorite}">${isFavorite ? '★' : '☆'}</button>
        ${percent > 0 ? `<span class="card-saving">−${percent}% к ориентиру</span>` : ''}
      </div>
      <div class="card-content">
        <div class="card-kicker"><span>${escapeHTML(item.brand || (item.local ? 'ВАШ ПРИМЕР' : 'ДЕМО-КАТЕГОРИЯ'))}</span>${item.local ? '<span class="manual-tag">ЛОКАЛЬНО</span>' : ''}</div>
        <button class="card-title" type="button" data-open="${escapeHTML(item.id)}">${escapeHTML(item.title)}</button>
        <div class="card-price-row"><div class="card-price-block"><strong class="card-price">${money(item.price)}</strong><span class="card-reference">Ориентир <s>${money(item.reference)}</s></span></div><div class="card-card-score ${score === null ? 'unrated' : ''}"><span class="card-score-number">${score === null ? '—' : score}</span><span>${score === null ? 'без оценки' : 'демо-балл'}</span></div></div>
        <div class="card-bottom"><span class="risk-label ${riskClass}">${escapeHTML(item.local ? 'Не оценивалось' : `Риск: ${risk}`)}</span><button class="details-link" type="button" data-open="${escapeHTML(item.id)}">Подробнее <span aria-hidden="true">→</span></button></div>
      </div>
    </article>`
  }

  function updateCategoryCounts() {
    const categories = { all: items.length, tech: 0, home: 0, fashion: 0 }
    items.forEach((item) => { if (categories[item.category] !== undefined) categories[item.category] += 1 })
    for (const [category, count] of Object.entries(categories)) {
      const node = byId(`count-${category}`)
      if (node) node.textContent = String(count)
    }
    byId('favorite-count').textContent = String(favorites.size)
  }

  function render() {
    let visible = items.filter((item) => {
      if (selectedCategory !== 'all' && item.category !== selectedCategory) return false
      if (onlyFavorites && !favorites.has(item.id)) return false
      if (searchTerm) {
        const haystack = `${item.title} ${item.brand || ''} ${item.category || ''} ${item.region || ''}`.toLocaleLowerCase('ru-RU')
        if (!haystack.includes(searchTerm.toLocaleLowerCase('ru-RU'))) return false
      }
      if (maxPrice && Number(item.price) > Number(maxPrice)) return false
      return true
    })

    if (sortSelect.value === 'price') visible.sort((a, b) => Number(a.price) - Number(b.price))
    else if (sortSelect.value === 'rating') visible.sort((a, b) => (Number(b.rating) || -1) - (Number(a.rating) || -1))
    else visible.sort((a, b) => savings(b) - savings(a))

    grid.innerHTML = visible.map(renderCard).join('')
    emptyState.hidden = visible.length > 0
    grid.hidden = visible.length === 0
    countText.textContent = `${visible.length} ${visible.length === 1 ? 'пример' : visible.length > 1 && visible.length < 5 ? 'примера' : 'примеров'} в подборке`
    updateCategoryCounts()
  }

  function findItem(id) { return items.find((item) => item.id === id) }

  function showDetails(id) {
    const item = findItem(id)
    if (!item) return
    const score = Number.isFinite(Number(item.rating)) ? `${item.rating} / 100` : 'не оценивался'
    const risk = item.local ? 'не оценивался' : item.risk || 'не указан'
    const percent = savings(item)
    const tone = safeTones.has(item.tone) ? item.tone : 'green'
    const emoji = escapeHTML(item.emoji || categoryEmojis[item.category] || '📦')
    byId('detail-content').innerHTML = `
      <div class="detail-art card-art tone-${tone}" aria-hidden="true"><span class="product-glyph">${emoji}</span></div>
      <div class="detail-kicker">${escapeHTML(categoryLabels[item.category] || 'ПРИМЕР')} · ${escapeHTML(item.local ? 'ВАША ЛОКАЛЬНАЯ КАРТОЧКА' : 'ДЕМОНСТРАЦИЯ')}</div>
      <h2 id="detail-title">${escapeHTML(item.title)}</h2>
      <p class="detail-summary">${escapeHTML(item.description || 'Это демонстрационная карточка для интерактивного знакомства с интерфейсом.')}</p>
      <div class="detail-metrics"><div class="detail-metric"><small>Цена в примере</small><strong>${money(item.price)}</strong></div><div class="detail-metric"><small>Ваш ориентир</small><strong>${money(item.reference)}</strong></div><div class="detail-metric"><small>Разница</small><strong>${percent > 0 ? `−${percent}%` : percent < 0 ? `+${Math.abs(percent)}%` : '0%'}</strong></div><div class="detail-metric"><small>Состояние</small><strong>${escapeHTML(item.condition || 'Не указано')}</strong></div><div class="detail-metric"><small>Условный балл</small><strong>${escapeHTML(score)}</strong></div><div class="detail-metric"><small>Риск</small><strong>${escapeHTML(risk)}</strong></div></div>
      <div class="detail-disclaimer"><strong>Важно:</strong> ${item.local ? 'ориентир введён вами вручную; карточка сохранена только в этом браузере.' : 'данные вымышлены и не являются объявлением или рыночной оценкой.'}</div>
      <div class="dialog-actions"><button class="button button-outline" type="button" data-close>Закрыть</button><button class="button button-dark" type="button" data-detail-favorite="${escapeHTML(item.id)}">${favorites.has(item.id) ? '★ В избранном' : '☆ В избранное'}</button></div>`
    detailDialog.showModal()
  }

  function closeDialog(dialog) { if (dialog?.open) dialog.close() }

  document.querySelectorAll('[data-close]').forEach((button) => button.addEventListener('click', () => {
    closeDialog(button.closest('dialog'))
  }))

  document.querySelectorAll('dialog').forEach((dialog) => dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close()
  }))

  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target.closest('[data-close], [data-open], [data-favorite], [data-detail-favorite]') : null
    if (!target) return
    if (target.matches('[data-close]')) {
      closeDialog(target.closest('dialog'))
      return
    }
    if (target.dataset.favorite) {
      event.preventDefault()
      const id = target.dataset.favorite
      favorites.has(id) ? favorites.delete(id) : favorites.add(id)
      saveFavorites()
      render()
      return
    }
    if (target.dataset.detailFavorite) {
      const id = target.dataset.detailFavorite
      favorites.has(id) ? favorites.delete(id) : favorites.add(id)
      saveFavorites()
      showDetails(id)
      render()
      return
    }
    if (target.dataset.open) showDetails(target.dataset.open)
  })

  byId('category-tabs').addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('[data-category]') : null
    if (!button) return
    selectedCategory = button.dataset.category
    byId('category-tabs').querySelectorAll('[data-category]').forEach((tab) => {
      const active = tab === button
      tab.classList.toggle('active', active)
      tab.setAttribute('aria-pressed', String(active))
    })
    render()
  })

  searchInput.addEventListener('input', () => { searchTerm = searchInput.value.trim(); render() })
  priceInput.addEventListener('input', () => { maxPrice = priceInput.value; render() })
  sortSelect.addEventListener('change', render)
  favoriteFilter.addEventListener('click', () => {
    onlyFavorites = !onlyFavorites
    favoriteFilter.setAttribute('aria-pressed', String(onlyFavorites))
    favoriteFilter.querySelector('span').textContent = onlyFavorites ? '★' : '☆'
    render()
  })

  function openAddDialog() {
    byId('add-form').reset()
    addDialog.showModal()
  }
  byId('add-open').addEventListener('click', openAddDialog)
  byId('empty-add').addEventListener('click', openAddDialog)
  byId('add-form').addEventListener('submit', (event) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const title = String(form.get('title') || '').trim()
    const category = String(form.get('category') || 'tech')
    const price = Number(form.get('price'))
    const reference = Number(form.get('reference'))
    if (!title || !Number.isFinite(price) || !Number.isFinite(reference) || price <= 0 || reference <= 0) return
    const categoryMap = { tech: 'Техника', home: 'Дом', fashion: 'Одежда' }
    const item = {
      id: `local-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      title, category, brand: 'ВАШ ПРИМЕР', price, reference,
      emoji: categoryEmojis[category] || '📦', tone: category === 'tech' ? 'blue' : category === 'home' ? 'green' : 'pink',
      condition: 'Не указано', region: 'Только в этом браузере', rating: null, risk: 'Не оценивался', local: true,
      description: `Вы добавили этот ${categoryMap[category] || 'товар'} как локальный пример. Ценовой ориентир введён вами вручную и не проверялся сервисом.`,
    }
    items = [...items, item]
    saveLocalItems()
    selectedCategory = 'all'
    onlyFavorites = false
    favoriteFilter.setAttribute('aria-pressed', 'false')
    favoriteFilter.querySelector('span').textContent = '☆'
    searchInput.value = ''
    priceInput.value = ''
    searchTerm = ''
    maxPrice = ''
    byId('category-tabs').querySelectorAll('[data-category]').forEach((tab) => {
      const active = tab.dataset.category === 'all'
      tab.classList.toggle('active', active)
      tab.setAttribute('aria-pressed', String(active))
    })
    render()
    closeDialog(addDialog)
    byId('demo').scrollIntoView({ behavior: 'smooth', block: 'start' })
  })

  byId('dismiss-notice').addEventListener('click', () => {
    byId('dismiss-notice').closest('.demo-notice').hidden = true
  })

  byId('reset-local').addEventListener('click', () => {
    const hasLocalData = items.some((item) => item.local) || favorites.size > 0
    if (!hasLocalData) {
      byId('dismiss-notice').closest('.demo-notice').hidden = false
      return
    }
    if (!window.confirm('Удалить добавленные в этом браузере примеры и сбросить избранное?')) return
    items = demoItems.slice()
    favorites = new Set()
    try { localStorage.removeItem(STORAGE_ITEMS); localStorage.removeItem(STORAGE_FAVORITES) } catch { /* local storage is optional */ }
    onlyFavorites = false
    favoriteFilter.setAttribute('aria-pressed', 'false')
    favoriteFilter.querySelector('span').textContent = '☆'
    render()
  })

  function openConnect() { connectDialog.showModal() }
  byId('connect-button').addEventListener('click', openConnect)
  byId('trust-connect').addEventListener('click', openConnect)
  byId('mobile-connect').addEventListener('click', () => { closeMobileMenu(); openConnect() })

  const menuButton = byId('menu-button')
  const mobileNav = byId('mobile-nav')
  function closeMobileMenu() {
    mobileNav.hidden = true
    menuButton.setAttribute('aria-expanded', 'false')
  }
  menuButton.addEventListener('click', () => {
    mobileNav.hidden = !mobileNav.hidden
    menuButton.setAttribute('aria-expanded', String(!mobileNav.hidden))
  })
  mobileNav.querySelectorAll('a').forEach((link) => link.addEventListener('click', closeMobileMenu))

  document.addEventListener('keydown', (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault()
      searchInput.focus()
      searchInput.select()
    }
  })

  byId('year').textContent = String(new Date().getFullYear())
  updateCategoryCounts()
  render()
})()
