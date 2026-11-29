<?php
/**
 * Plugin Name: Twigs
 * Description: Lets Twigs (twig.vertexfold.com) change your theme on a private preview copy, then publish it after you approve. Every PHP file is syntax-checked before it's written, and the live theme is backed up first.
 * Version: 0.1.0
 * Requires PHP: 7.4
 * Author: Twigs
 */

if (!defined('ABSPATH')) {
    exit;
}

const TWIGS_DEFAULT_URL = 'https://twig.vertexfold.com';
const TWIGS_TEXT_TYPES = ['php', 'css', 'js', 'json', 'html', 'htm', 'txt', 'svg', 'twig', 'md', 'xml', 'scss'];
const TWIGS_MAX_FILE = 1048576; // 1 MB: themes' code files are far smaller

function twigs_url(): string
{
    return rtrim(defined('TWIGS_URL') ? TWIGS_URL : get_option('twigs_url', TWIGS_DEFAULT_URL), '/');
}

/* ------------------------------------------------------------------ connect */

add_action('admin_menu', function () {
    add_options_page('Twigs', 'Twigs', 'manage_options', 'twigs', 'twigs_settings_page');
});

function twigs_settings_page(): void
{
    if (!current_user_can('manage_options')) {
        return;
    }
    $connected = (bool) get_option('twigs_key_hash');
    echo '<div class="wrap"><h1>Twigs</h1>';
    if ($connected) {
        echo '<p><strong>Connected.</strong> Ask for changes at <a href="' . esc_url(twigs_url()) . '" target="_blank">' . esc_html(twigs_url()) . '</a> or on WhatsApp.</p>';
        echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
        wp_nonce_field('twigs_disconnect');
        echo '<input type="hidden" name="action" value="twigs_disconnect"><button class="button">Disconnect</button></form>';
    } else {
        echo '<p>Connect this site to Twigs. Twigs changes a private copy of your theme; your live site only changes when you approve.</p>';
        echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
        wp_nonce_field('twigs_connect');
        echo '<input type="hidden" name="action" value="twigs_connect"><button class="button button-primary">Connect to Twigs</button></form>';
    }
    echo '</div>';
}

// "Connect": a one-time token goes to Twigs in the browser; Twigs then calls /connect with it
// server-to-server and gets the site key there, so the key never passes through a browser.
add_action('admin_post_twigs_connect', function () {
    if (!current_user_can('manage_options') || !check_admin_referer('twigs_connect')) {
        wp_die('Not allowed');
    }
    $token = wp_generate_password(40, false);
    set_transient('twigs_connect_token', hash('sha256', $token), 15 * MINUTE_IN_SECONDS);
    wp_redirect(twigs_url() . '/auth/wordpress?' . http_build_query(['site' => home_url('/'), 'token' => $token]));
    exit;
});

add_action('admin_post_twigs_disconnect', function () {
    if (!current_user_can('manage_options') || !check_admin_referer('twigs_disconnect')) {
        wp_die('Not allowed');
    }
    delete_option('twigs_key_hash');
    wp_safe_redirect(admin_url('options-general.php?page=twigs'));
    exit;
});

/* ------------------------------------------------------------------ REST API for Twigs */

add_action('rest_api_init', function () {
    register_rest_route('twigs/v1', '/connect', ['methods' => 'POST', 'callback' => 'twigs_rest_connect', 'permission_callback' => '__return_true']);
    foreach (['files' => 'GET', 'preview' => 'POST', 'publish' => 'POST'] as $route => $method) {
        register_rest_route('twigs/v1', '/' . $route, ['methods' => $method, 'callback' => 'twigs_rest_' . $route, 'permission_callback' => 'twigs_authorized']);
    }
});

function twigs_rest_connect(WP_REST_Request $req)
{
    $expected = get_transient('twigs_connect_token');
    $token = (string) $req->get_param('token');
    if (!$expected || !$token || !hash_equals($expected, hash('sha256', $token))) {
        return new WP_Error('twigs_bad_token', 'This connect link expired. Click Connect to Twigs again.', ['status' => 403]);
    }
    delete_transient('twigs_connect_token'); // single use
    $key = wp_generate_password(48, false);
    update_option('twigs_key_hash', hash('sha256', $key), false);
    return ['key' => $key, 'site' => home_url('/'), 'name' => get_bloginfo('name'), 'theme' => get_stylesheet()];
}

function twigs_authorized(WP_REST_Request $req): bool
{
    $hash = get_option('twigs_key_hash');
    $auth = (string) $req->get_header('authorization');
    $key = stripos($auth, 'Bearer ') === 0 ? substr($auth, 7) : (string) $req->get_header('x_twigs_key'); // some hosts drop Authorization
    return $hash && $key && hash_equals($hash, hash('sha256', $key));
}

function twigs_theme_dir(): string
{
    return get_stylesheet_directory();
}

/** Theme-relative path that is safe to read or write (no "..", known text types only). */
function twigs_clean_path(string $path): ?string
{
    $path = ltrim(str_replace('\\', '/', $path), '/');
    if ($path === '' || strpos($path, '..') !== false || strpos($path, "\0") !== false) {
        return null;
    }
    $ext = strtolower(pathinfo($path, PATHINFO_EXTENSION));
    return in_array($ext, TWIGS_TEXT_TYPES, true) ? $path : null;
}

function twigs_rest_files()
{
    $root = twigs_theme_dir();
    $out = [];
    $it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($root, FilesystemIterator::SKIP_DOTS));
    foreach ($it as $file) {
        $rel = substr($file->getPathname(), strlen($root) + 1);
        $rel = str_replace('\\', '/', $rel);
        if (strpos($rel, 'node_modules/') === 0 || !twigs_clean_path($rel) || $file->getSize() > TWIGS_MAX_FILE) {
            continue;
        }
        $out[$rel] = base64_encode(file_get_contents($file->getPathname()));
    }
    return ['theme' => get_stylesheet(), 'files' => $out];
}

/** Check every PHP file parses, so a bad edit can't take the site down. Returns an error or null. */
function twigs_check(array $files): ?WP_Error
{
    foreach ($files as $path => $b64) {
        if ($b64 === null || strtolower(pathinfo($path, PATHINFO_EXTENSION)) !== 'php') {
            continue;
        }
        try {
            token_get_all(base64_decode($b64), TOKEN_PARSE);
        } catch (ParseError $e) {
            return new WP_Error('twigs_php', "$path has a PHP error on line {$e->getLine()}: {$e->getMessage()}", ['status' => 422]);
        }
    }
    return null;
}

/** files: {path: base64 content, or null to delete}. Writes them under $dir. */
function twigs_write(string $dir, array $files): void
{
    foreach ($files as $path => $b64) {
        $target = $dir . '/' . $path;
        if ($b64 === null) {
            if (is_file($target)) {
                unlink($target);
            }
            continue;
        }
        wp_mkdir_p(dirname($target));
        file_put_contents($target, base64_decode($b64));
    }
}

function twigs_files_param(WP_REST_Request $req)
{
    $clean = [];
    foreach ((array) $req->get_param('files') as $path => $b64) {
        $p = twigs_clean_path((string) $path);
        if (!$p) {
            return new WP_Error('twigs_path', "Twigs won't touch $path", ['status' => 400]);
        }
        $clean[$p] = $b64 === null ? null : (string) $b64;
    }
    return $clean;
}

function twigs_copy_dir(string $from, string $to): void
{
    wp_mkdir_p($to);
    $it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($from, FilesystemIterator::SKIP_DOTS), RecursiveIteratorIterator::SELF_FIRST);
    foreach ($it as $item) {
        $dest = $to . '/' . substr($item->getPathname(), strlen($from) + 1);
        $item->isDir() ? wp_mkdir_p($dest) : copy($item->getPathname(), $dest);
    }
}

/** A private copy of the live theme for one Twigs chat, with that chat's files on top. */
function twigs_rest_preview(WP_REST_Request $req)
{
    $chat = preg_replace('/[^a-z0-9]/', '', strtolower((string) $req->get_param('chat')));
    $files = twigs_files_param($req);
    if (is_wp_error($files)) {
        return $files;
    }
    if (!$chat || ($err = twigs_check($files))) {
        return $err ?? new WP_Error('twigs_chat', 'missing chat', ['status' => 400]);
    }
    $live = get_stylesheet();
    $copy = "$live-twigs-$chat";
    $dir = get_theme_root() . '/' . $copy;
    if ($req->get_param('fresh') || !is_dir($dir)) {
        if (is_dir($dir)) {
            twigs_remove_dir($dir);
        }
        twigs_copy_dir(twigs_theme_dir(), $dir);
    }
    twigs_write($dir, $files);
    $previews = get_option('twigs_previews', []);
    $secret = $previews[$copy]['secret'] ?? wp_generate_password(24, false);
    $previews[$copy] = ['secret' => $secret, 'live' => $live];
    update_option('twigs_previews', $previews, false);
    return ['preview_param' => 'twigs_preview=' . $secret, 'theme' => $copy];
}

function twigs_remove_dir(string $dir): void
{
    $it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($dir, FilesystemIterator::SKIP_DOTS), RecursiveIteratorIterator::CHILD_FIRST);
    foreach ($it as $item) {
        $item->isDir() ? rmdir($item->getPathname()) : unlink($item->getPathname());
    }
    rmdir($dir);
}

/** Put approved files on the live theme, after a backup of what they replace. */
function twigs_rest_publish(WP_REST_Request $req)
{
    $files = twigs_files_param($req);
    if (is_wp_error($files)) {
        return $files;
    }
    if ($err = twigs_check($files)) {
        return $err;
    }
    $root = twigs_theme_dir();
    $backup = WP_CONTENT_DIR . '/twigs-backups/' . get_stylesheet() . '-' . gmdate('Ymd-His');
    foreach (array_keys($files) as $path) {
        if (is_file("$root/$path")) {
            wp_mkdir_p(dirname("$backup/$path"));
            copy("$root/$path", "$backup/$path");
        }
    }
    twigs_write($root, $files);
    return ['live_url' => home_url('/'), 'backup' => basename($backup), 'files' => array_keys($files)];
}

/* ------------------------------------------------------------------ preview: ?twigs_preview=<secret> */

function twigs_preview_theme(): ?array
{
    static $found = false;
    if ($found !== false) {
        return $found;
    }
    $secret = $_GET['twigs_preview'] ?? ($_COOKIE['twigs_preview'] ?? '');
    $found = null;
    if ($secret) {
        foreach (get_option('twigs_previews', []) as $copy => $p) {
            if (hash_equals($p['secret'], (string) $secret) && is_dir(get_theme_root() . '/' . $copy)) {
                $found = ['copy' => $copy] + $p;
                if (isset($_GET['twigs_preview']) && !headers_sent()) {
                    setcookie('twigs_preview', $secret, 0, COOKIEPATH ?: '/', COOKIE_DOMAIN, is_ssl(), true); // stay in the preview while browsing
                }
                break;
            }
        }
    }
    return $found;
}

// Only this visitor sees the copy; everyone else keeps the live theme.
add_filter('stylesheet', function ($stylesheet) {
    $p = twigs_preview_theme();
    return $p && $stylesheet === $p['live'] ? $p['copy'] : $stylesheet;
});
add_filter('template', function ($template) {
    $p = twigs_preview_theme();
    // a theme without a parent is its own template, so the copy stands in for both
    return $p && $template === $p['live'] ? $p['copy'] : $template;
});
