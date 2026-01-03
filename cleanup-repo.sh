#!/bin/bash

# Cleanup script to remove temporary files
# This script removes temporary debug/fix scripts and consolidates documentation

cd /Users/iamaditya010/Documents/Code/dataengineeringapp

echo "🧹 Starting repository cleanup..."
echo ""

# Remove temporary GA4 debug/test scripts
echo "1. Removing temporary GA4 debug scripts..."
rm -f deploy/debug-ga4-on-server.sh
rm -f deploy/debug-ga4-tracking.sh
rm -f deploy/deep-ga4-debug.sh
rm -f deploy/final-ga4-debug.sh
rm -f deploy/final-ga4-verification.sh
rm -f deploy/test-ga4-template-direct.sh
rm -f deploy/test-template-context.sh
rm -f deploy/test-template-rendering.sh
rm -f deploy/check-ga4-in-html.sh
rm -f deploy/quick-fix-ga4-env.sh
rm -f deploy/fix-ga4-env-loading.sh
rm -f deploy/add-missing-analytics.sh
rm -f deploy/server-ga4-fix.sh
rm -f deploy/deploy-ga4-fix.sh
rm -f deploy/copy-ga4-fix.sh
rm -f deploy/add-ga4-to-systemd.sh
rm -f deploy/ensure-env-file.sh
rm -f setup_ga4.sh
echo "   ✅ Removed GA4 debug scripts"

# Remove temporary Metabase fix/diagnose scripts
echo "2. Removing temporary Metabase fix scripts..."
rm -f deploy/fix-metabase-*.sh
rm -f deploy/diagnose-metabase-*.sh
rm -f deploy/check-metabase-*.sh
rm -f deploy/validate-metabase-*.sh
rm -f deploy/quick-fix-metabase.sh
rm -f deploy/stop-metabase.sh
rm -f deploy/setup-metabase-*.sh
rm -f deploy/continue-metabase-setup.sh
rm -f deploy/fix-mysql-*.sh
rm -f deploy/fix-ubuntu-*.sh
rm -f deploy/fix-postgres-docker-access.sh
rm -f deploy/whitelist-docker-network-mysql.sh
rm -f deploy/fix-metabase-*.sh 2>/dev/null
echo "   ✅ Removed Metabase fix scripts"

# Remove temporary blog fix scripts
echo "3. Removing temporary blog fix scripts..."
rm -f deploy/fix-blog-404.sh
rm -f deploy/check-blog-deployment.sh
rm -f deploy/deploy-blog.sh
rm -f deploy/test-blog-import.sh
rm -f complete_upload_fix.sh
rm -f fix_admin_interface.sh
rm -f setup_upload_interface.sh
rm -f upload_blog_post.sh
rm -f fix_cms_interface.sh
rm -f fix_blog_setup.sh
rm -f setup_digitalocean_blog.sh
rm -f setup_blog.sh
echo "   ✅ Removed blog fix scripts"

# Remove temporary lineage/debug scripts
echo "4. Removing temporary lineage/debug scripts..."
rm -f deploy/debug-lineage.sh
rm -f deploy/fix-lineage.sh
rm -f deploy/fix-lineage-complete.sh
rm -f deploy/test-lineage.sh
rm -f deploy/simple-lineage-fix.sh
rm -f deploy/deploy-openlineage.sh
rm -f deploy/debug-high-cpu.sh
rm -f debug-visualization-deploy.sh
rm -f deploy-visualization-now.sh
rm -f deploy-metabase-visualization.sh
echo "   ✅ Removed lineage/debug scripts"

# Remove temporary emergency/fix scripts
echo "5. Removing temporary emergency/fix scripts..."
rm -f deploy/emergency-fix.sh
rm -f deploy/fix-all-issues.sh
rm -f deploy/fix-deployment.sh
rm -f deploy/fix-login-issue.sh
rm -f deploy/fix-navigation.sh
rm -f deploy/fix-user-isolation.sh
rm -f deploy/fix-nginx-datakru.sh
rm -f deploy/quick-fix.sh
rm -f deploy/complete-fix.sh
rm -f deploy/COMPLETE_DEBUG_AND_FIX.sh
rm -f emergency_restore_datakru.sh
rm -f deploy_code_review_fix.sh
rm -f setup_https.sh
rm -f diagnose_domain_issue.sh
echo "   ✅ Removed emergency/fix scripts"

# Remove temporary test/check scripts
echo "6. Removing temporary test/check scripts..."
rm -f deploy/check-architecture.sh
rm -f deploy/check-ports-and-services.sh
rm -f deploy/check-docker-resources.sh
rm -f deploy/find-resource-hogs.sh
rm -f deploy/system-health-check.sh
rm -f deploy/security-audit.sh
rm -f deploy/verify-miner-removed.sh
rm -f deploy/remove-miner-and-fix-limits.sh
rm -f deploy/apply-all-container-limits.sh
rm -f deploy/apply-limits-now.sh
rm -f deploy/setup-metabase-boot-limits.sh
rm -f deploy/fix-metabase-limits-proper.sh
rm -f deploy/optimize-system.sh
rm -f deploy/limit-docker-resources.sh
rm -f check-server-resources.sh
rm -f optimize-server-resources.sh
echo "   ✅ Removed test/check scripts"

# Remove temporary monitoring/utility scripts
echo "7. Removing temporary monitoring scripts..."
rm -f deploy/monitor-users.sh
rm -f deploy/verify-deployment.sh
rm -f deploy/quick-copy.sh
rm -f deploy/copy-files-to-server.sh
rm -f deploy/SCP_DEPLOY_COMMANDS.sh
rm -f deploy/add-https-visualization.sh
rm -f deploy/setup-visualization-route.sh
rm -f deploy/validate-visualization-route.sh
rm -f deploy/fix-metabase-yaml-simple.sh
rm -f deploy/fix-metabase-site-url.sh
rm -f deploy/fix-registry-name.sh
rm -f deploy/quick-setup.sh
echo "   ✅ Removed monitoring scripts"

# Keep essential scripts (commented out - don't remove these)
# - deploy/init-database.sh
# - deploy/setup-nginx.sh
# - deploy/deploy-to-k8s.sh
# - deploy/build-and-push.sh
# - deploy/setup-nginx-ingress.sh
# - deploy/marquez-setup.sh
# - deploy/setup-cloud-database.sh
# - generate-secrets.sh
# - deploy-to-dev.sh
# - setup-local-dev-branch.sh

echo ""
echo "📄 Cleaning up documentation..."

# Remove duplicate/temporary GA4 documentation (keep GOOGLE_ANALYTICS_SETUP.md)
rm -f GA4_CRITICAL_FIX.md
rm -f GA4_FIX_APPLIED.md
rm -f GA4_TROUBLESHOOTING.md
rm -f GA4_VERIFICATION_STEPS.md
rm -f GA4_SYSTEMD_SETUP.md
rm -f SETUP_GA4_NOW.md
rm -f GA4_DEPLOYMENT_GUIDE.md
rm -f INTEGRATION_COMPLETE.md
rm -f QUICK_START_GA4.md
rm -f ANALYTICS_IMPLEMENTATION_SUMMARY.md
rm -f deploy/DEPLOY_GA4_FIX.md
rm -f deploy/DEPLOY_TEMPLATES_FIX.md
rm -f deploy/FIX_EMPTY_GA4_ID.md
rm -f deploy/FIX_MISSING_ANALYTICS.md
rm -f deploy/QUICK_GA4_FIX.md
rm -f deploy/SCP_GA4_FIX_COMMANDS.md
echo "   ✅ Removed duplicate GA4 docs (kept GOOGLE_ANALYTICS_SETUP.md)"

# Remove temporary fix documentation
rm -f deploy/DEPLOY_ROBUST_FIX.md
rm -f deploy/DEPLOY_STRUCTURAL_FIX.md
rm -f deploy/manual-fix-steps.md
rm -f deploy/VISUALIZATION_ROUTE_SETUP.md
echo "   ✅ Removed temporary fix docs"

# Remove duplicate blog setup docs (keep BLOG_SETUP.md)
rm -f digitalocean_blog_setup.md
rm -f blog_setup_guide.md
rm -f blog_post_template.md
echo "   ✅ Removed duplicate blog docs (kept BLOG_SETUP.md)"

# Remove duplicate dev setup docs (keep DEV_ENVIRONMENT_SETUP.md)
rm -f DEV_QUICK_START.md
rm -f DEV_SETUP_SUMMARY.md
echo "   ✅ Removed duplicate dev docs (kept DEV_ENVIRONMENT_SETUP.md)"

# Remove duplicate Metabase docs (keep main ones)
rm -f deploy/DIGITALOCEAN_CONSOLE_GUIDE.md
rm -f deploy/QUICK_MONITORING_GUIDE.md
echo "   ✅ Removed duplicate Metabase docs"

echo ""
echo "✅ Cleanup complete!"
echo ""
echo "📊 Summary:"
echo "   - Removed temporary debug/fix scripts"
echo "   - Consolidated documentation"
echo "   - Kept essential deployment scripts"
echo ""
echo "📝 Remaining essential scripts:"
echo "   - deploy/init-database.sh"
echo "   - deploy/setup-nginx.sh"
echo "   - deploy/deploy-to-k8s.sh"
echo "   - deploy/build-and-push.sh"
echo "   - generate-secrets.sh"
echo "   - deploy-to-dev.sh"
echo "   - setup-local-dev-branch.sh"
echo ""
