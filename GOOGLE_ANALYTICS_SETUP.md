# Google Analytics 4 (GA4) Setup Guide

This guide explains how to set up and use Google Analytics 4 (GA4) tracking in the DataKru application.

## Overview

The application includes comprehensive Google Analytics 4 tracking that monitors:
- **Page views** - Every page visit is tracked
- **User interactions** - Button clicks, form submissions, file uploads
- **Drop-off points** - Where users leave the site
- **Scroll depth** - How far users scroll on pages (25%, 50%, 75%, 90%)
- **Time on page** - How long users spend on each page
- **Exit intent** - When users try to leave the page
- **Tool usage** - Which data tools are being accessed
- **Blog engagement** - Reading time and engagement metrics
- **Navigation patterns** - Link clicks and user flow
- **Error tracking** - JavaScript errors and exceptions

## Setup Instructions

### Step 1: Get Your Google Analytics 4 Measurement ID

1. Go to [Google Analytics](https://analytics.google.com/)
2. Create a new GA4 property (or use an existing one)
3. Navigate to **Admin** → **Data Streams** → **Web**
4. Copy your **Measurement ID** (format: `G-XXXXXXXXXX`)

### Step 2: Set Environment Variable

Add the GA4 Measurement ID as an environment variable:

**Option A: Using .env file (Recommended for development)**
```bash
# Create or edit .env file in project root
echo "GA_MEASUREMENT_ID=G-XXXXXXXXXX" >> .env
```

**Option B: Export environment variable (Linux/Mac)**
```bash
export GA_MEASUREMENT_ID=G-XXXXXXXXXX
```

**Option C: Set in system environment (Windows)**
```cmd
set GA_MEASUREMENT_ID=G-XXXXXXXXXX
```

**Option D: Set in production environment**
- For Docker: Add to `docker-compose.yml` or Dockerfile
- For cloud platforms: Set in environment variables section
- For Kubernetes: Add to ConfigMap or Secrets

### Step 3: Restart Application

After setting the environment variable, restart your application:

```bash
# If using uvicorn directly
uvicorn app.main:app --reload

# If using Docker
docker-compose restart

# If using systemd
sudo systemctl restart datakru
```

## Verification

### Check if GA4 is Loaded

1. Open your application in a browser
2. Open Developer Tools (F12)
3. Go to **Network** tab
4. Filter by "gtag" or "analytics"
5. You should see requests to `www.googletagmanager.com`

### Check in Google Analytics

1. Go to Google Analytics dashboard
2. Navigate to **Reports** → **Realtime**
3. Visit your website
4. You should see your visit appear in real-time (may take a few seconds)

## What Gets Tracked

### Automatic Tracking

The following events are automatically tracked:

1. **Page Views**
   - Every page load
   - Includes page path, title, and location

2. **Scroll Depth**
   - 25%, 50%, 75%, and 90% scroll milestones
   - Helps identify content engagement

3. **Time on Page**
   - Tracked every 30 seconds
   - Total time when user leaves page

4. **Button Clicks**
   - All button and link clicks
   - Includes button text and ID

5. **Form Submissions**
   - All form submissions
   - Includes form ID and action

6. **File Uploads**
   - File name, size, and type
   - Helps track data ingestion usage

7. **Tool Access**
   - Which data tools are accessed
   - Tool name and page path

8. **Blog Engagement**
   - Reading time estimation
   - Word count
   - Blog post views

9. **Navigation**
   - Internal and external link clicks
   - Link text and destination

10. **Exit Intent**
    - When users try to leave
    - Time spent before exit

11. **Page Exit**
    - Final scroll depth
    - Total time on page

12. **Errors**
    - JavaScript errors
    - Exception tracking

### Custom Event Tracking

You can manually track custom events using:

```javascript
// Track a custom event
window.trackCustomEvent('event_name', {
    'event_category': 'category_name',
    'event_label': 'label_text',
    'value': 123
});
```

## Viewing Analytics Data

### Real-time Reports

1. Go to Google Analytics
2. Navigate to **Reports** → **Realtime**
3. See active users, page views, and events

### Engagement Reports

1. Navigate to **Reports** → **Engagement**
2. View:
   - Pages and screens
   - Events
   - Conversions

### User Flow

1. Navigate to **Reports** → **User acquisition**
2. See how users navigate through your site

### Custom Reports

Create custom reports for:
- Tool usage by user
- Drop-off points
- Most popular pages
- User engagement metrics

## Troubleshooting

### GA4 Not Loading

**Problem**: No requests to Google Analytics in Network tab

**Solutions**:
1. Check if `GA_MEASUREMENT_ID` environment variable is set
2. Verify the measurement ID format (should start with `G-`)
3. Check browser console for errors
4. Ensure no ad blockers are interfering
5. Verify the analytics.js file is loading: `/static/js/analytics.js`

### Events Not Showing

**Problem**: Page views work but custom events don't appear

**Solutions**:
1. Wait 24-48 hours for events to appear in standard reports
2. Check Real-time reports for immediate verification
3. Verify `gtag` function is available (check browser console)
4. Check browser console for JavaScript errors

### Missing Data

**Problem**: Some pages or events not tracked

**Solutions**:
1. Verify all templates include the GA4 snippet
2. Check that `analytics.js` is loaded on all pages
3. Verify no JavaScript errors preventing tracking
4. Check if pages are using correct template (base.html or tools/base.html)

## Privacy Considerations

### GDPR Compliance

- Google Analytics collects user data
- Consider implementing:
  - Cookie consent banner
  - Privacy policy updates
  - Data retention settings in GA4

### IP Anonymization

To anonymize IP addresses, update the GA4 configuration in `templates/analytics/ga4_snippet.html`:

```javascript
gtag('config', '{{ ga_measurement_id }}', {
    'anonymize_ip': true
});
```

## Advanced Configuration

### Custom Dimensions

Add custom dimensions in Google Analytics and track them:

```javascript
gtag('event', 'custom_event', {
    'custom_parameter': 'value'
});
```

### Enhanced E-commerce

For e-commerce tracking, add product and transaction data:

```javascript
gtag('event', 'purchase', {
    'transaction_id': 'T12345',
    'value': 29.99,
    'currency': 'USD',
    'items': [{
        'item_id': 'SKU123',
        'item_name': 'Product Name',
        'price': 29.99,
        'quantity': 1
    }]
});
```

## Files Modified

The following files were added/modified for GA4 integration:

1. **`templates/analytics/ga4_snippet.html`** - GA4 tracking snippet
2. **`static/js/analytics.js`** - Enhanced tracking JavaScript
3. **`app/utils/analytics.py`** - Analytics utility functions
4. **`app/main.py`** - GA4 ID configuration
5. **All template files** - Added GA4 snippet includes

## Support

For issues or questions:
- Check Google Analytics documentation: https://developers.google.com/analytics
- Review browser console for errors
- Verify environment variables are set correctly
- Check that all template files include the GA4 snippet

## Next Steps

1. Set up your GA4 property
2. Add the measurement ID to environment variables
3. Restart the application
4. Verify tracking in Real-time reports
5. Set up custom reports for your specific needs
6. Configure goals and conversions
7. Set up alerts for important events
