window.addEventListener('DOMContentLoaded', function() {
  // Initialize Google Analytics with consent mode
  window.dataLayer = window.dataLayer || [];

  function gtag() {
    dataLayer.push(arguments);
  }

  // Check for pre-existing consent
  try {
    var stored = localStorage.getItem('wreckship_cookie_consent');
    if (stored) {
      var parsed = JSON.parse(stored);
      if (parsed && typeof parsed === 'object') {
        // Apply existing consent settings
        gtag('consent', 'default', parsed);
      }
    }
  } catch (e) {
    // Privacy mode or no localStorage
  }

  // Track page view with detailed metrics
  gtag('config', 'G-XXXXXXXXXX', {
    'page_path': location.pathname + location.search + location.hash,
    'page_title': document.title
  });

  // Custom events tracking
  const trackEvent = function(eventName, params) {
    gtag('event', eventName, params || {});
    console.log('[Analytics]', eventName, params);
  };

  // Track wreck page visits
  if (window.location.pathname.match(/^\/wreck\//)) {
    trackEvent('view_wreck_page', {
      'wreck_name': window.wreckData?.name || 'Unknown',
      'wreck_date': window.wreckData?.date || 'Unknown',
      'casualty_count': window.wreckData?.deaths || 'Unknown'
    });
  }

  // Track interaction events
  document.body.addEventListener('click', function(e) {
    const target = e.target.closest('[data-track-event]');
    if (target) {
      const eventName = target.getAttribute('data-track-event');
      const eventData = {};
      const dataAttributes = target.getAttribute('data-attributes');

      if (dataAttributes) {
        try {
          Object.assign(eventData, JSON.parse(dataAttributes));
        } catch (err) {
          console.warn('Failed to parse event attributes', err);
        }
      }

      trackEvent(eventName, eventData);
    }
  });

  // Track scroll depth for engagement
  let scrollDepth = 0;
  const trackScrollDepth = function() {
    const windowHeight = window.innerHeight;
    const documentHeight = document.documentElement.scrollHeight;
    const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
    const scrollable = documentHeight - windowHeight;
    const depth = (scrollTop / scrollable * 100).toFixed(0);

    if (depth - scrollDepth >= 25) {
      trackEvent('scroll_depth', {
        'depth_percent': depth
      });
      scrollDepth = depth;
    }

    // Track time on page (every 5 seconds)
    if (performance.now() - window.pageViewStartTime > 5000) {
      trackEvent('time_on_page', {
        'duration_seconds': Math.round(performance.now() - window.pageViewStartTime / 1000)
      });
      window.pageViewStartTime = performance.now();
    }
  };

  // Track navigation clicks
  document.querySelectorAll('a[href]').forEach(link => {
    link.addEventListener('click', function() {
      const href = this.getAttribute('href');
      trackEvent('click_link', {
        'link_href': href,
        'link_text': this.textContent.trim().substring(0, 50)
      });
    });
  });

  // Track filter usage
  document.querySelectorAll('[data-filter-chip]').forEach(chip => {
    chip.addEventListener('click', function() {
      trackEvent('filter_application', {
        'filter_category': this.getAttribute('data-filter-chip')
      });
    });
  });

  // Track detail panel opens
  document.getElementById('detailClose')?.addEventListener('click', function() {
    trackEvent('close_detail_panel');
  });

  // Initialize scroll tracking
  window.addEventListener('scroll', trackScrollDepth);
  window.addEventListener('load', function() {
    window.pageViewStartTime = performance.now();
    trackScrollDepth();
  });

  // Console for debugging (remove before production)
  // Note:.analyticsDebug = trackEvent;
  // console.log('Analytics initialized. Use analyticsDebug("eventName", params) to debug.');
});
