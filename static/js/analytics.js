/**
 * Enhanced Google Analytics 4 Tracking
 * Tracks page views, user interactions, drop-offs, scroll depth, and custom events
 */

// Initialize analytics tracking
(function() {
    'use strict';

    // Check if gtag is available
    if (typeof gtag === 'undefined') {
        console.warn('Google Analytics not loaded');
        return;
    }

    // Track page view with additional context
    function trackPageView() {
        const pagePath = window.location.pathname + window.location.search;
        const pageTitle = document.title;
        const pageLocation = window.location.href;
        
        // Get user agent info
        const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
        const screenSize = window.innerWidth + 'x' + window.innerHeight;
        
        gtag('event', 'page_view', {
            'page_path': pagePath,
            'page_title': pageTitle,
            'page_location': pageLocation,
            'device_type': isMobile ? 'mobile' : 'desktop',
            'screen_size': screenSize,
            'timestamp': new Date().toISOString()
        });
    }

    // Track scroll depth
    let scrollDepthTracked = {
        25: false,
        50: false,
        75: false,
        90: false
    };

    function trackScrollDepth() {
        const windowHeight = window.innerHeight;
        const documentHeight = document.documentElement.scrollHeight;
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollPercent = Math.round((scrollTop / (documentHeight - windowHeight)) * 100);

        // Track milestone scroll depths
        Object.keys(scrollDepthTracked).forEach(depth => {
            if (scrollPercent >= parseInt(depth) && !scrollDepthTracked[depth]) {
                scrollDepthTracked[depth] = true;
                gtag('event', 'scroll', {
                    'event_category': 'engagement',
                    'event_label': depth + '%',
                    'value': parseInt(depth)
                });
            }
        });
    }

    // Track time on page
    let timeOnPageStart = Date.now();
    let timeOnPageInterval;

    function trackTimeOnPage() {
        const timeSpent = Math.round((Date.now() - timeOnPageStart) / 1000); // in seconds
        
        // Track every 30 seconds
        if (timeSpent > 0 && timeSpent % 30 === 0) {
            gtag('event', 'time_on_page', {
                'event_category': 'engagement',
                'value': timeSpent,
                'time_spent': timeSpent
            });
        }
    }

    // Track exit intent (when user tries to leave)
    function trackExitIntent() {
        document.addEventListener('mouseout', function(e) {
            if (!e.toElement && !e.relatedTarget) {
                const timeOnPage = Math.round((Date.now() - timeOnPageStart) / 1000);
                gtag('event', 'exit_intent', {
                    'event_category': 'engagement',
                    'time_on_page': timeOnPage,
                    'page_path': window.location.pathname
                });
            }
        });
    }

    // Track button clicks
    function trackButtonClicks() {
        document.addEventListener('click', function(e) {
            const target = e.target.closest('button, a.btn, .btn, input[type="submit"]');
            if (target) {
                const buttonText = target.textContent.trim() || target.value || target.getAttribute('aria-label') || 'Unknown';
                const buttonId = target.id || target.className || 'no-id';
                const href = target.href || window.location.href;
                
                gtag('event', 'button_click', {
                    'event_category': 'interaction',
                    'event_label': buttonText,
                    'button_id': buttonId,
                    'button_text': buttonText,
                    'link_url': href,
                    'page_path': window.location.pathname
                });
            }
        });
    }

    // Track form submissions
    function trackFormSubmissions() {
        document.addEventListener('submit', function(e) {
            const form = e.target;
            const formId = form.id || 'unknown';
            const formAction = form.action || window.location.href;
            const formMethod = form.method || 'post';
            
            gtag('event', 'form_submit', {
                'event_category': 'engagement',
                'event_label': formId,
                'form_id': formId,
                'form_action': formAction,
                'form_method': formMethod,
                'page_path': window.location.pathname
            });
        });
    }

    // Track file uploads
    function trackFileUploads() {
        document.addEventListener('change', function(e) {
            if (e.target.type === 'file' && e.target.files.length > 0) {
                const fileInput = e.target;
                const fileName = e.target.files[0].name;
                const fileSize = e.target.files[0].size;
                const fileType = e.target.files[0].type;
                
                gtag('event', 'file_upload', {
                    'event_category': 'interaction',
                    'event_label': fileName,
                    'file_name': fileName,
                    'file_size': fileSize,
                    'file_type': fileType,
                    'page_path': window.location.pathname
                });
            }
        });
    }

    // Track tool usage
    function trackToolUsage() {
        // Track when users access different tools
        const currentPath = window.location.pathname;
        if (currentPath.includes('/tools/')) {
            const toolName = currentPath.split('/tools/')[1]?.split('/')[0] || 'unknown';
            gtag('event', 'tool_access', {
                'event_category': 'tool_usage',
                'event_label': toolName,
                'tool_name': toolName,
                'page_path': currentPath
            });
        }
    }

    // Track navigation clicks
    function trackNavigationClicks() {
        document.addEventListener('click', function(e) {
            const link = e.target.closest('a');
            if (link && link.href) {
                const linkText = link.textContent.trim();
                const linkUrl = link.href;
                const isExternal = link.hostname !== window.location.hostname;
                
                gtag('event', 'link_click', {
                    'event_category': 'navigation',
                    'event_label': linkText,
                    'link_url': linkUrl,
                    'link_text': linkText,
                    'is_external': isExternal,
                    'page_path': window.location.pathname
                });
            }
        });
    }

    // Track search queries (if search functionality exists)
    function trackSearch() {
        const searchForms = document.querySelectorAll('form[action*="search"], input[type="search"]');
        searchForms.forEach(function(form) {
            form.addEventListener('submit', function(e) {
                const searchInput = form.querySelector('input[type="search"], input[name*="search"], input[name*="query"]');
                if (searchInput && searchInput.value) {
                    gtag('event', 'search', {
                        'event_category': 'engagement',
                        'search_term': searchInput.value,
                        'page_path': window.location.pathname
                    });
                }
            });
        });
    }

    // Track video plays (if videos exist)
    function trackVideoPlays() {
        const videos = document.querySelectorAll('video');
        videos.forEach(function(video) {
            video.addEventListener('play', function() {
                gtag('event', 'video_play', {
                    'event_category': 'media',
                    'video_title': video.getAttribute('title') || 'Unknown',
                    'page_path': window.location.pathname
                });
            });
        });
    }

    // Track errors
    function trackErrors() {
        window.addEventListener('error', function(e) {
            gtag('event', 'exception', {
                'description': e.message,
                'fatal': false,
                'page_path': window.location.pathname
            });
        });
    }

    // Track page visibility (when user switches tabs)
    function trackPageVisibility() {
        document.addEventListener('visibilitychange', function() {
            if (document.hidden) {
                const timeOnPage = Math.round((Date.now() - timeOnPageStart) / 1000);
                gtag('event', 'page_hidden', {
                    'event_category': 'engagement',
                    'time_on_page': timeOnPage,
                    'page_path': window.location.pathname
                });
            } else {
                timeOnPageStart = Date.now(); // Reset timer when page becomes visible
            }
        });
    }

    // Track drop-off points (track when user leaves page)
    function trackPageExit() {
        window.addEventListener('beforeunload', function() {
            const timeOnPage = Math.round((Date.now() - timeOnPageStart) / 1000);
            const scrollPercent = Math.round(
                (window.pageYOffset / (document.documentElement.scrollHeight - window.innerHeight)) * 100
            );
            
            gtag('event', 'page_exit', {
                'event_category': 'engagement',
                'time_on_page': timeOnPage,
                'scroll_depth': scrollPercent,
                'page_path': window.location.pathname
            }, {
                'transport_type': 'beacon' // Use beacon for reliable tracking on page unload
            });
        });
    }

    // Track blog post engagement
    function trackBlogEngagement() {
        if (window.location.pathname.includes('/blogs/')) {
            // Track reading time
            const article = document.querySelector('article, .blog-content, .post-content');
            if (article) {
                const wordCount = article.textContent.split(/\s+/).length;
                const readingTime = Math.ceil(wordCount / 200); // Average reading speed: 200 words/min
                
                gtag('event', 'blog_view', {
                    'event_category': 'content',
                    'event_label': document.title,
                    'reading_time': readingTime,
                    'word_count': wordCount,
                    'page_path': window.location.pathname
                });
            }
        }
    }

    // Initialize all tracking
    function initAnalytics() {
        // Initial page view
        trackPageView();
        
        // Track tool usage
        trackToolUsage();
        
        // Track blog engagement
        trackBlogEngagement();
        
        // Scroll tracking
        window.addEventListener('scroll', trackScrollDepth, { passive: true });
        
        // Time on page tracking
        timeOnPageInterval = setInterval(trackTimeOnPage, 30000); // Every 30 seconds
        
        // Exit intent tracking
        trackExitIntent();
        
        // Button clicks
        trackButtonClicks();
        
        // Form submissions
        trackFormSubmissions();
        
        // File uploads
        trackFileUploads();
        
        // Navigation clicks
        trackNavigationClicks();
        
        // Search tracking
        trackSearch();
        
        // Video plays
        trackVideoPlays();
        
        // Error tracking
        trackErrors();
        
        // Page visibility
        trackPageVisibility();
        
        // Page exit tracking
        trackPageExit();
    }

    // Start tracking when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initAnalytics);
    } else {
        initAnalytics();
    }

    // Clean up interval on page unload
    window.addEventListener('beforeunload', function() {
        if (timeOnPageInterval) {
            clearInterval(timeOnPageInterval);
        }
    });

    // Expose custom tracking function for manual events
    window.trackCustomEvent = function(eventName, eventParams) {
        gtag('event', eventName, eventParams);
    };

})();
