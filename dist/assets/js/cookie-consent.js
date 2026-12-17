(function(){let l="wreckship_cookie_consent";function r(n){typeof window.gtag=="function"&&window.gtag("consent","update",n),window.dispatchEvent(new CustomEvent("wreckship-consent-updated",{detail:n}))}function o(){try{let n=localStorage.getItem(l);return n?JSON.parse(n):null}catch{return null}}function u(n){try{localStorage.setItem(l,JSON.stringify(n))}catch(t){console.warn("Unable to save cookie consent preference",t)}}function y(n){return{analytics_storage:(e=>e?"granted":"denied")(n),ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"}}function d(){if(document.getElementById("wreckshipConsentBanner"))return;let n=o(),t=document.createElement("div");t.id="wreckshipConsentBanner",t.className="consent-banner",t.setAttribute("role","region"),t.setAttribute("aria-label","Cookie Consent Notice"),t.innerHTML=`
      <div class="consent-banner-content">
        <div class="consent-banner-text">
          <h3 class="consent-banner-title">Cookie & Privacy Choices</h3>
          <p class="consent-banner-desc">
            Wreckship uses essential cookies to operate. Optional analytics cookies help us understand how the map is used so we can improve it. We do not show ads. You can accept analytics, reject non-essential cookies, or customize your preferences anytime. View our <a href="/privacy/">Privacy Policy</a> and <a href="/cookies/">Cookie Policy</a>.
          </p>
        </div>
        <div class="consent-banner-actions">
          <button id="consentAcceptAll" class="consent-btn consent-btn-primary">Accept Analytics</button>
          <button id="consentRejectNonEssential" class="consent-btn consent-btn-secondary">Reject Non-Essential</button>
          <button id="consentCustomize" class="consent-btn consent-btn-outline">Customize</button>
        </div>
      </div>
    `;let e=document.createElement("div");e.id="wreckshipConsentModal",e.className="consent-modal-overlay",e.setAttribute("role","dialog"),e.setAttribute("aria-modal","true"),e.setAttribute("aria-labelledby","consentModalTitle"),e.style.display="none",e.innerHTML=`
      <div class="consent-modal-content">
        <div class="consent-modal-header">
          <h2 id="consentModalTitle" class="consent-modal-title">Cookie Preferences</h2>
          <button id="consentModalClose" class="consent-modal-close" aria-label="Close cookie settings">&times;</button>
        </div>
        <div class="consent-modal-body">
          <p class="consent-modal-intro">Manage your privacy choices below. Essential cookies are required for fundamental site operation and cannot be disabled. Advertising cookies are not used.</p>

          <div class="consent-category">
            <div class="consent-category-header">
              <label class="consent-toggle-label">
                <input type="checkbox" checked disabled>
                <span class="consent-toggle-title">Essential Cookies</span>
              </label>
              <span class="consent-badge">Always Active</span>
            </div>
            <p class="consent-category-desc">Required for security, site navigation, and 3D map rendering.</p>
          </div>

          <div class="consent-category">
            <div class="consent-category-header">
              <label class="consent-toggle-label">
                <input type="checkbox" id="consentAnalyticsToggle">
                <span class="consent-toggle-title">Analytics Cookies</span>
              </label>
            </div>
            <p class="consent-category-desc">Allows us to analyze site performance, vessel searches, and traffic trends to improve Wreckship.</p>
          </div>
        </div>
        <div class="consent-modal-footer">
          <button id="consentSaveCustom" class="consent-btn consent-btn-primary">Save Preferences</button>
        </div>
      </div>
    `,document.body.appendChild(t),document.body.appendChild(e),t.style.display=n?"none":"block";let c=document.getElementById("consentAnalyticsToggle");function a(s){let i=y(s);u(i),r(i),t.style.display="none",e.style.display="none"}document.getElementById("consentAcceptAll").addEventListener("click",function(){a(!0)}),document.getElementById("consentRejectNonEssential").addEventListener("click",function(){a(!1)}),document.getElementById("consentCustomize").addEventListener("click",function(){let s=o()||{analytics_storage:"denied"};c.checked=s.analytics_storage==="granted",e.style.display="flex"}),document.getElementById("consentModalClose").addEventListener("click",function(){e.style.display="none"}),e.addEventListener("click",function(s){s.target===e&&(e.style.display="none")}),document.getElementById("consentSaveCustom").addEventListener("click",function(){a(c.checked)}),document.addEventListener("click",function(s){if(s.target.closest('a[href="#cookie-settings"], .open-cookie-settings, [data-open-cookie-settings]')){s.preventDefault();let p=o()||{analytics_storage:"denied"};c.checked=p.analytics_storage==="granted",e.style.display="flex"}})}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",d):d()})();
