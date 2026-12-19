#!/usr/bin/env python3
"""Install the NEXUS motion-only layer without changing page markup or layout."""
from __future__ import annotations

from pathlib import Path
import sys

INDEX_PATH = Path("index.html")
STYLE_START = "<!-- NEXUS MOTION V1 STYLE START -->"
STYLE_END = "<!-- NEXUS MOTION V1 STYLE END -->"
SCRIPT_START = "<!-- NEXUS MOTION V1 SCRIPT START -->"
SCRIPT_END = "<!-- NEXUS MOTION V1 SCRIPT END -->"
MARKER = "NEXUS MOTION V1"

CSS = r'''<style id="nexus-motion-v1-style">
/* Same NEXUS design and layout: motion-only enhancements. */
:root:not([data-motion="off"]) .nav-button,
:root:not([data-motion="off"]) .analysis-tab,
:root:not([data-motion="off"]) .library-tab,
:root:not([data-motion="off"]) .primary-button,
:root:not([data-motion="off"]) .quiet-button,
:root:not([data-motion="off"]) .icon-button,
:root:not([data-motion="off"]) .choice-button {
  transition: color 190ms ease, background-color 190ms ease, border-color 190ms ease,
    box-shadow 190ms ease, transform 190ms cubic-bezier(.2,.7,.2,1),
    translate 190ms cubic-bezier(.2,.7,.2,1), filter 190ms ease;
}
:root:not([data-motion="off"]) button:active {
  transform: scale(.975);
  transition-duration: 80ms;
}
:root:not([data-motion="off"]) .analysis-tab.active,
:root:not([data-motion="off"]) .library-tab.active {
  animation: nexus-motion-tab-in 230ms cubic-bezier(.2,.7,.2,1) both;
}
:root:not([data-motion="off"]) .nav-button.active svg {
  animation: nexus-motion-icon-in 260ms cubic-bezier(.2,.7,.2,1) both;
}
:root:not([data-motion="off"]) .reader {
  transform-origin: 50% 100%;
}
:root:not([data-motion="off"]) .modal-backdrop.open .reader {
  animation: nexus-motion-card-expand 260ms cubic-bezier(.2,.75,.2,1) both;
}
:root:not([data-motion="off"]) details[open] > :not(summary) {
  animation: nexus-motion-detail-expand 220ms ease both;
}
:root:not([data-motion="off"]) .toast.show {
  animation: nexus-motion-toast-in 210ms cubic-bezier(.2,.7,.2,1) both;
}
:root:not([data-motion="off"]) .story.nexus-motion-arrive {
  animation: nexus-motion-story-in 280ms cubic-bezier(.2,.7,.2,1) both;
  animation-delay: var(--nexus-motion-delay, 0ms);
}
:root:not([data-motion="off"]) .primary-button,
:root:not([data-motion="off"]) .icon-button {
  translate: var(--nexus-magnet-x, 0px) var(--nexus-magnet-y, 0px);
}
@keyframes nexus-motion-tab-in {
  from { transform: scale(.975); filter: brightness(.94); }
  to { transform: scale(1); filter: brightness(1); }
}
@keyframes nexus-motion-icon-in {
  from { transform: translateY(2px) scale(.88) rotate(-5deg); }
  to { transform: translateY(0) scale(1) rotate(0); }
}
@keyframes nexus-motion-card-expand {
  from { opacity: .65; transform: translateY(13px) scale(.985); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes nexus-motion-detail-expand {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes nexus-motion-toast-in {
  from { opacity: 0; transform: translate(-50%, 10px) scale(.98); }
  to { opacity: 1; transform: translate(-50%, 0) scale(1); }
}
@keyframes nexus-motion-story-in {
  from { opacity: 0; transform: translateY(7px); }
  to { opacity: 1; transform: translateY(0); }
}
#nexus-motion-spotlight {
  position: fixed;
  z-index: 25;
  left: 0;
  top: 0;
  width: 300px;
  height: 300px;
  border-radius: 50%;
  pointer-events: none;
  opacity: 0;
  transform: translate3d(-500px,-500px,0);
  background: radial-gradient(circle, rgba(var(--accent-rgb),.105) 0%, rgba(var(--accent-rgb),.035) 36%, transparent 70%);
  transition: opacity 180ms ease;
  contain: layout paint;
}
@media (hover: hover) and (pointer: fine) {
  :root:not([data-motion="off"]) .primary-button:hover,
  :root:not([data-motion="off"]) .quiet-button:hover,
  :root:not([data-motion="off"]) .icon-button:hover { transform: scale(1.018); }
  :root:not([data-motion="off"]) .nav-button:hover svg { transform: translateY(-1px) scale(1.045); }
}
@media (prefers-reduced-motion: reduce) {
  #nexus-motion-spotlight { display: none !important; }
  .story.nexus-motion-arrive,
  .analysis-tab.active,
  .library-tab.active,
  .nav-button.active svg,
  .modal-backdrop.open .reader,
  .toast.show { animation: none !important; }
  .primary-button, .icon-button { translate: none !important; }
}
</style>'''

SCRIPT = r'''<script id="nexus-motion-v1-script">
(() => {
  'use strict';
  if (window.__NEXUS_MOTION_V1__) return;
  window.__NEXUS_MOTION_V1__ = true;

  const reducedQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const finePointerQuery = window.matchMedia('(hover: hover) and (pointer: fine)');
  const motionEnabled = () => document.documentElement.dataset.motion !== 'off' && !reducedQuery.matches;
  const pageOrder = ['home', 'news', 'analysis', 'library', 'studio'];

  // Directional page transitions. A new navigation cancels the previous animation.
  document.addEventListener('click', event => {
    if (!motionEnabled()) return;
    const trigger = event.target.closest('[data-page], [data-go]');
    if (!trigger) return;
    const destination = trigger.dataset.page || trigger.dataset.go;
    const currentPage = document.querySelector('.page.active');
    const targetPage = document.getElementById('page-' + destination);
    if (!currentPage || !targetPage || currentPage === targetPage) return;
    const from = pageOrder.indexOf(currentPage.id.replace('page-', ''));
    const to = pageOrder.indexOf(destination);
    const forward = to < 0 || from < 0 ? true : to > from;
    requestAnimationFrame(() => {
      if (!motionEnabled() || !targetPage.classList.contains('active')) return;
      targetPage.getAnimations().forEach(animation => animation.cancel());
      const distance = 11;
      const animation = targetPage.animate([
        { opacity: .72, transform: `translate3d(${forward ? distance : -distance}px,0,0)` },
        { opacity: 1, transform: 'translate3d(0,0,0)' }
      ], {
        duration: document.documentElement.dataset.motion === 'immersive' ? 290 : 220,
        easing: 'cubic-bezier(.2,.7,.2,1)',
        fill: 'both'
      });
      animation.finished.then(() => animation.cancel()).catch(() => {});
    });
  }, true);

  // Count-up only on existing numeric counters; the text and dimensions stay unchanged.
  function readInteger(element) {
    const value = element.textContent.trim().replace(/[\s\u00a0]/g, '');
    return /^\d+$/.test(value) ? Number(value) : null;
  }
  function writeCounterFrame(element, value) {
    element.dataset.nexusMotionFrame = '1';
    element.textContent = String(value);
    element.__nexusMotionDisplayed = value;
    queueMicrotask(() => { delete element.dataset.nexusMotionFrame; });
  }
  function animateCounter(element, target, from) {
    if (!motionEnabled()) {
      writeCounterFrame(element, target);
      element.__nexusMotionTarget = target;
      return;
    }
    if (element.__nexusMotionFrameId) cancelAnimationFrame(element.__nexusMotionFrameId);
    const startValue = Number.isFinite(from) ? from : 0;
    const duration = document.documentElement.dataset.motion === 'immersive' ? 520 : 390;
    let startedAt = 0;
    element.__nexusMotionTarget = target;
    const tick = timestamp => {
      if (!startedAt) startedAt = timestamp;
      const progress = Math.min(1, (timestamp - startedAt) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      writeCounterFrame(element, Math.round(startValue + (target - startValue) * eased));
      if (progress < 1 && motionEnabled()) {
        element.__nexusMotionFrameId = requestAnimationFrame(tick);
      } else {
        element.__nexusMotionFrameId = 0;
        writeCounterFrame(element, target);
      }
    };
    element.__nexusMotionFrameId = requestAnimationFrame(tick);
  }
  ['analysisArticles', 'analysisSources', 'homeSavedCount', 'memoryActive', 'memoryDormant'].forEach(id => {
    const element = document.getElementById(id);
    if (!element) return;
    const initial = readInteger(element);
    if (initial === null) return;
    element.__nexusMotionTarget = 0;
    element.__nexusMotionDisplayed = initial > 0 && motionEnabled() ? 0 : initial;
    if (initial > 0 && motionEnabled()) writeCounterFrame(element, 0);
    const observer = new MutationObserver(() => {
      if (element.dataset.nexusMotionFrame === '1') return;
      const target = readInteger(element);
      if (target === null || target === element.__nexusMotionTarget) return;
      const current = Number.isFinite(element.__nexusMotionDisplayed) ? element.__nexusMotionDisplayed : 0;
      animateCounter(element, target, current);
    });
    observer.observe(element, { childList: true, characterData: true, subtree: true });
    if (initial > 0) animateCounter(element, initial, 0);
  });

  // Existing article cards enter with a short stagger after filtering or sorting.
  function animateStoryList(container) {
    if (!motionEnabled()) return;
    const cards = [...container.children].filter(element => element.classList && element.classList.contains('story'));
    cards.forEach((card, index) => {
      card.getAnimations().forEach(animation => animation.cancel());
      card.classList.remove('nexus-motion-arrive');
      card.style.setProperty('--nexus-motion-delay', String(Math.min(index, 8) * 22) + 'ms');
    });
    requestAnimationFrame(() => cards.forEach(card => {
      if (card.isConnected) card.classList.add('nexus-motion-arrive');
    }));
  }
  ['newsStories', 'homeStories'].forEach(id => {
    const container = document.getElementById(id);
    if (!container) return;
    const observer = new MutationObserver(() => animateStoryList(container));
    observer.observe(container, { childList: true });
    animateStoryList(container);
  });

  // Desktop-only magnetic response and a very subtle pointer spotlight.
  let spotlight = null;
  let spotlightFrame = 0;
  let pointerX = -500;
  let pointerY = -500;
  if (finePointerQuery.matches && motionEnabled()) {
    spotlight = document.createElement('div');
    spotlight.id = 'nexus-motion-spotlight';
    spotlight.setAttribute('aria-hidden', 'true');
    document.body.appendChild(spotlight);
  }
  document.addEventListener('pointermove', event => {
    if (!motionEnabled() || !finePointerQuery.matches) return;
    const button = event.target.closest('.primary-button, .icon-button');
    if (button) {
      const rect = button.getBoundingClientRect();
      const dx = Math.max(-3, Math.min(3, (event.clientX - (rect.left + rect.width / 2)) * .055));
      const dy = Math.max(-3, Math.min(3, (event.clientY - (rect.top + rect.height / 2)) * .055));
      button.style.setProperty('--nexus-magnet-x', dx.toFixed(2) + 'px');
      button.style.setProperty('--nexus-magnet-y', dy.toFixed(2) + 'px');
    }
    if (spotlight) {
      pointerX = event.clientX - 150;
      pointerY = event.clientY - 150;
      if (!spotlightFrame) spotlightFrame = requestAnimationFrame(() => {
        spotlight.style.transform = `translate3d(${pointerX}px,${pointerY}px,0)`;
        spotlight.style.opacity = '.9';
        spotlightFrame = 0;
      });
    }
  }, { passive: true });
  document.addEventListener('pointerout', event => {
    const button = event.target.closest && event.target.closest('.primary-button, .icon-button');
    if (button && (!event.relatedTarget || !button.contains(event.relatedTarget))) {
      button.style.setProperty('--nexus-magnet-x', '0px');
      button.style.setProperty('--nexus-magnet-y', '0px');
    }
  }, { passive: true });
  document.addEventListener('pointerleave', () => {
    if (spotlight) spotlight.style.opacity = '0';
  });
  reducedQuery.addEventListener?.('change', event => {
    if (event.matches && spotlight) spotlight.style.display = 'none';
  });
  const motionObserver = new MutationObserver(() => {
    if (document.documentElement.dataset.motion === 'off') {
      document.querySelectorAll('.primary-button, .icon-button').forEach(button => {
        button.style.removeProperty('--nexus-magnet-x');
        button.style.removeProperty('--nexus-magnet-y');
      });
      if (spotlight) spotlight.style.opacity = '0';
    }
  });
  motionObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-motion'] });
})();
</script>'''


def _upsert_block(source: str, start: str, end: str, block: str, anchor: str) -> str:
    start_count, end_count = source.count(start), source.count(end)
    if start_count != end_count or start_count > 1:
        raise ValueError("Marqueurs d'animation existants incomplets ou dupliques.")
    if start_count == 1:
        first = source.index(start)
        last = source.index(end, first) + len(end)
        return source[:first] + block + source[last:]
    if source.count(anchor) != 1:
        raise ValueError(f"Ancre HTML inattendue : {anchor}")
    return source.replace(anchor, block + "\n" + anchor, 1)


def patch_index(source: str) -> str:
    if 'id="page-home"' not in source or 'id="page-analysis"' not in source:
        raise ValueError("Structure des pages NEXUS inattendue : index.html non modifie.")
    updated = _upsert_block(
        source, STYLE_START, STYLE_END,
        STYLE_START + "\n" + CSS + "\n" + STYLE_END,
        "</head>",
    )
    updated = _upsert_block(
        updated, SCRIPT_START, SCRIPT_END,
        SCRIPT_START + "\n" + SCRIPT + "\n" + SCRIPT_END,
        "</body>",
    )
    if updated.count(STYLE_START) != 1 or updated.count(SCRIPT_START) != 1:
        raise ValueError("Verification de l'integration motion echouee.")
    if updated.index(STYLE_START) > updated.index("</head>"):
        raise ValueError("Le style motion doit rester dans head.")
    if updated.index(SCRIPT_START) > updated.index("</body>"):
        raise ValueError("Le script motion doit etre place avant body fermant.")
    return updated


def main() -> int:
    if not INDEX_PATH.is_file():
        print("ERREUR MOTION NEXUS : index.html introuvable.", file=sys.stderr)
        return 1
    original = INDEX_PATH.read_text(encoding="utf-8")
    try:
        updated = patch_index(original)
    except ValueError as error:
        print(f"ERREUR MOTION NEXUS : {error}", file=sys.stderr)
        return 1
    if updated == original:
        print("NEXUS MOTION V1 : animations deja integrees.")
        return 0
    temporary = INDEX_PATH.with_suffix(".html.tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(INDEX_PATH)
    print("NEXUS MOTION V1 : couche de mouvement integree sans modifier le layout.")
    print("- Pression des boutons, onglets et compteurs animes.")
    print("- Ouverture des details et du lecteur, navigation directionnelle.")
    print("- Micro-magnetisme et spotlight limites aux pointeurs desktop.")
    print("- Arrivee animee des listes, animations interruptibles et respect de motion off.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
