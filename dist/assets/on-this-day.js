/**
 * On This Day - Daily Historical Wrecks
 * Shows wrecks that happened on today's date across history
 */

class OnThisDay {
    constructor() {
        this.wrecksByDate = new Map();
        this.currentIndex = 0;
        this.autoPlay = true;
        this.autoPlayInterval = null;
        this.init();
    }

    async init() {
        await this.loadWrecksByDate();
        this.renderToday();
        this.setupControls();
        this.startAutoPlay();
    }

    async loadWrecksByDate() {
        try {
            // Load from pre-generated JSON
            const response = await fetch('/data/on-this-day.json');
            if (!response.ok) {
                // Fallback: compute from wrecks data
                await this.computeFromWrecks();
                return;
            }
            const data = await response.json();
            this.wrecksByDate = new Map(Object.entries(data));
        } catch (e) {
            console.warn('OnThisDay: Using fallback computation', e);
            await this.computeFromWrecks();
        }
    }

    async computeFromWrecks() {
        // Load all wrecks and group by month-day
        const response = await fetch('/data/wrecks_combined.json');
        const wrecks = await response.json();

        wrecks.forEach(w => {
            if (!w.date) return;
            const dateStr = String(w.date);
            const match = dateStr.match(/(\d{1,2})[-\/](\d{1,2})/);
            if (match) {
                const key = `${match[1].padStart(2, '0')}-${match[2].padStart(2, '0')}`;
                if (!this.wrecksByDate.has(key)) {
                    this.wrecksByDate.set(key, []);
                }
                this.wrecksByDate.get(key).push(w);
            }
        });

        // Sort each day's wrecks by year
        this.wrecksByDate.forEach(arr => {
            arr.sort((a, b) => {
                const ya = parseInt(String(a.date).substring(0, 4)) || 9999;
                const yb = parseInt(String(b.date).substring(0, 4)) || 9999;
                return ya - yb;
            });
        });
    }

    getTodayKey() {
        const now = new Date();
        return `${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    }

    getTodayWrecks() {
        return this.wrecksByDate.get(this.getTodayKey()) || [];
    }

    renderToday() {
        const container = document.getElementById('onThisDay');
        if (!container) return;

        const wrecks = this.getTodayWrecks();
        if (wrecks.length === 0) {
            container.innerHTML = `
                <div class="otd-empty">
                    <p>No recorded wrecks for today.</p>
                    <a href="/wrecks/" class="otd-browse">Browse all wrecks →</a>
                </div>
            `;
            return;
        }

        // Show first wreck, with carousel for multiple
        this.currentIndex = 0;
        this.renderWreck(wrecks[this.currentIndex], wrecks.length);
    }

    renderWreck(wreck, totalCount) {
        const container = document.getElementById('onThisDay');
        if (!container) return;

        const slug = this.slugify(wreck.name);
        const year = String(wreck.date).substring(0, 4) || '?';
        const deaths = wreck.deaths || 'Unknown';
        const sea = wreck.sea || 'Unknown location';
        const cls = wreck.cls || 'other';

        const colors = {
            military: '#e8734a',
            ferry: '#2dd4bf',
            submarine: '#a78bfa',
            cargo: '#e3b23c',
            enviro: '#c98b4a',
            submersible: '#7c5cbf',
            other: '#6b9080'
        };
        const color = colors[cls] || colors.other;

        const desc = wreck.desc || 'No description available.';
        const shortDesc = desc.length > 200 ? desc.substring(0, 200) + '...' : desc;

        container.innerHTML = `
            <div class="otd-card" style="border-left: 3px solid ${color};">
                <div class="otd-header">
                    <span class="otd-badge" style="background: ${color};">${cls.toUpperCase()}</span>
                    <span class="otd-date">${this.formatDate(wreck.date)}</span>
                </div>
                <h3 class="otd-title"><a href="/wreck/${slug}/">${wreck.name}</a></h3>
                <p class="otd-meta">${year} • ${this.formatDeaths(deaths)} casualties • ${sea}</p>
                <p class="otd-desc">${shortDesc}</p>
                ${totalCount > 1 ? `
                    <div class="otd-nav">
                        <span class="otd-counter">${this.currentIndex + 1} of ${totalCount}</span>
                        <div class="otd-controls">
                            <button class="otd-btn" data-action="prev" aria-label="Previous">‹</button>
                            <button class="otd-btn" data-action="play-pause" aria-label="Toggle auto-play">⏸</button>
                            <button class="otd-btn" data-action="next" aria-label="Next">›</button>
                        </div>
                    </div>
                ` : ''}
                <div class="otd-actions">
                    <button class="otd-btn otd-share" data-action="share" aria-label="Share this wreck">🔗 Share</button>
                    <button class="otd-btn otd-today" data-action="today" aria-label="Get today's wrecks">📧 This Day</button>
                </div>
                <a href="/wreck/${slug}/" class="otd-read-more">Read full story →</a>
            </div>
        `;

        // Attach event listeners
        container.querySelectorAll('.otd-btn').forEach(btn => {
            btn.addEventListener('click', (e) => this.handleControl(e.target.dataset.action, wrecks, wreck));
        });
    }

    handleControl(action, wrecks, wreck) {
        switch (action) {
            case 'prev':
                this.currentIndex = (this.currentIndex - 1 + wrecks.length) % wrecks.length;
                this.renderWreck(wrecks[this.currentIndex], wrecks.length);
                break;
            case 'next':
                this.currentIndex = (this.currentIndex + 1) % wrecks.length;
                this.renderWreck(wrecks[this.currentIndex], wrecks.length);
                break;
            case 'play-pause':
                this.toggleAutoPlay();
                break;
            case 'share':
                this.shareWreck(wreck);
                break;
            case 'today':
                this.subscribeToTodayUpdates(wreck);
                break;
        }
    }

    shareWreck(wreck) {
        const url = `${window.location.origin}/wreck/${this.slugify(wreck.name)}/`;
        const text = `On this day in ${String(wreck.date).substring(0, 4)}: ${wreck.name} - a ${wreck.cls} that ${wreck.sea}. Explore the full story at Wreckship.`;
        
        if (navigator.share) {
            navigator.share({ title: wreck.name, text, url }).catch(console.error);
        } else {
            navigator.clipboard.writeText(`${url} ${text}`).then(() => {
                alert('Link copied to clipboard!');
            });
        }
    }

    subscribeToTodayUpdates(wreck) {
        // Show subscription modal or redirect to newsletter signup
        const today = new Date();
        const monthNames = ['January', 'February', 'March', 'April', 'May', 'June', 
                           'July', 'August', 'September', 'October', 'November', 'December'];
        const dayName = monthNames[today.getMonth()] + ' ' + today.getDate();
        
        if (confirm(`Get daily "On This Day" shipwreck updates! Today is ${dayName}. ${wreck.name} happened on this day. OK to subscribe?`)) {
            window.location.href = '/#newsletter-signup';
        }
    }

    setupControls() {
        // Keyboard navigation
        document.addEventListener('keydown', (e) => {
            if (e.target.closest('#onThisDay')) {
                if (e.key === 'ArrowLeft') this.handleControl('prev', this.getTodayWrecks());
                if (e.key === 'ArrowRight') this.handleControl('next', this.getTodayWrecks());
                if (e.key === ' ') { e.preventDefault(); this.toggleAutoPlay(); }
            }
        });
    }

    startAutoPlay() {
        if (this.autoPlayInterval) clearInterval(this.autoPlayInterval);
        this.autoPlayInterval = setInterval(() => {
            if (this.autoPlay) {
                const wrecks = this.getTodayWrecks();
                if (wrecks.length > 1) {
                    this.handleControl('next', wrecks);
                }
            }
        }, 8000); // Change every 8 seconds
    }

    toggleAutoPlay() {
        this.autoPlay = !this.autoPlay;
        const btn = document.querySelector('.otd-btn[data-action="play-pause"]');
        if (btn) {
            btn.textContent = this.autoPlay ? '⏸' : '▶';
            btn.setAttribute('aria-label', this.autoPlay ? 'Pause auto-play' : 'Resume auto-play');
        }
    }

    slugify(text) {
        return text.toLowerCase()
            .replace(/[^\w\s-]/g, '')
            .replace(/[\s_-]+/g, '-')
            .replace(/^-+|-+$/g, '');
    }

    formatDate(dateStr) {
        if (!dateStr) return 'Unknown date';
        const match = String(dateStr).match(/(\d{4})[-\/](\d{1,2})[-\/](\d{1,2})/);
        if (match) {
            const date = new Date(match[1], match[2] - 1, match[3]);
            return date.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
        }
        return dateStr;
    }

    formatDeaths(deaths) {
        if (!deaths || deaths === 'Unknown') return 'Unknown';
        const n = parseInt(deaths);
        if (isNaN(n)) return deaths;
        return n > 999 ? (n/1000).toFixed(1) + 'k' : n.toString();
    }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    window.onThisDay = new OnThisDay();
});

// Also expose for module usage
if (typeof module !== 'undefined' && module.exports) {
    module.exports = OnThisDay;
}