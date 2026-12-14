<?php
/*
  TERU-RANK-FILE
  みんなの ランキングを さくらの ほうから とりに いく ための プログラム。

  さくらの「国外IPアドレスフィルター」を 有効に した ままでも うごく ように、FTP は つかわない。
  main に rank-server/ の へんこうが はいると、GitHub Actions が この ファイルを よぶ（合言葉つき）。
  この ファイルは GitHub に「main の いまの コミット」を たずねて、その コミットの rank-server/ の
  ファイルを とってきて いれかえる（よんだ がわが どの ファイルを とるかを えらぶ ことは できない）。

  さいしょの 1かいだけ、さくらの ファイルマネージャーで www/teru-rank/ に この ファイルを アップロード する。
  合言葉の ファイル config.php は、まだ ない ときに かぎり、さいしょに とどいた 合図（GitHub Actions が
  Secrets の RANK_KEY を おくる）の 合言葉で この ファイルが つくる。いちど できたら ウェブからは かえられない
  （かえる ときは ファイルマネージャーで config.php を けしてから もういちど 合図を おくる）。
*/
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

const REPO = 'shirobuncho-bit/my-first-project';
const FILES = ['rank.php', 'update.php'];

function out($a, $code = 200) { http_response_code($code); echo json_encode($a, JSON_UNESCAPED_UNICODE); exit; }

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') out(['ok' => false, 'err' => 'method'], 405);
$q = json_decode(file_get_contents('php://input', false, null, 0, 10000), true);
$cf = __DIR__ . '/config.php';
if (!is_file($cf)) { // さいしょの 合図：その 合言葉で config.php を つくる
  $k = is_array($q) ? ($q['key'] ?? null) : null;
  if (!is_string($k) || strlen($k) < 4 || strlen($k) > 200) out(['ok' => false, 'err' => 'key'], 403);
  if (file_put_contents($cf, '<?php return ' . var_export(['key' => $k], true) . ";\n", LOCK_EX) === false) out(['ok' => false, 'err' => 'write config'], 500);
  @chmod($cf, 0600);
}
$cfg = include $cf;
$real = is_array($cfg) && isset($cfg['key']) ? (string)$cfg['key'] : '';
if ($real === '') out(['ok' => false, 'err' => 'noconfig'], 500);
if (!is_array($q) || !is_string($q['key'] ?? null) || !hash_equals($real, $q['key'])) out(['ok' => false, 'err' => 'key'], 403);

function fetch($url) {
  $ua = 'teru-rank-updater';
  if (function_exists('curl_init')) {
    $c = curl_init($url);
    curl_setopt_array($c, [CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => true, CURLOPT_TIMEOUT => 20,
      CURLOPT_USERAGENT => $ua, CURLOPT_HTTPHEADER => ['Accept: application/vnd.github+json, text/plain']]);
    $t = curl_exec($c); $code = curl_getinfo($c, CURLINFO_HTTP_CODE); curl_close($c);
    return ($t !== false && $code === 200) ? $t : false;
  }
  $ctx = stream_context_create(['http' => ['timeout' => 20, 'header' => "User-Agent: $ua\r\nAccept: application/vnd.github+json, text/plain\r\n"]]);
  $t = @file_get_contents($url, false, $ctx);
  return $t === false ? false : $t;
}

// main の いまの コミット
$head = json_decode((string)fetch('https://api.github.com/repos/' . REPO . '/commits/main'), true);
$sha = is_array($head) ? ($head['sha'] ?? '') : '';
if (!preg_match('/^[0-9a-f]{40}$/', $sha)) out(['ok' => false, 'err' => 'head'], 502);

// ぜんぶ とれて、どれも この しかけの ファイルだと たしかめてから いれかえる
$got = [];
foreach (FILES as $f) {
  $t = fetch('https://raw.githubusercontent.com/' . REPO . "/$sha/rank-server/$f");
  if ($t === false || strncmp($t, '<?php', 5) !== 0 || strpos($t, 'TERU-RANK-FILE') === false) out(['ok' => false, 'err' => "fetch $f"], 502);
  $got[$f] = $t;
}
foreach ($got as $f => $t) {
  $tmp = __DIR__ . "/.$f.new";
  if (file_put_contents($tmp, $t) === false || !rename($tmp, __DIR__ . "/$f")) out(['ok' => false, 'err' => "write $f"], 500);
}
out(['ok' => true, 'sha' => substr($sha, 0, 7), 'files' => array_keys($got)]);
