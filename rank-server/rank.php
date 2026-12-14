<?php
/*
  TERU-RANK-FILE
  なぞって消すてるしのくんのゲーム：みんなの ランキング（さくらの レンタルサーバ で うごかす）

  GET  rank.php?mode=normal|akoo        … ランキング（上位 30。1人 1つ、その人の ベストだけ）
  GET  rank.php?replay=<rid>            … その しあいの リプレイ
  POST rank.php  {"op":"check","key"}   … 合言葉が あって いるか
  POST rank.php  {"op":"del","key","mode","name"} … じぶんの きろくを けす（その モードの その ニックネームの もの）
  POST rank.php  {"op":"add","key","mode","name","s","k","id","d","rid","rec"} … スコアを とうろく

  合言葉は config.php（さいしょに 1かいだけ ファイルマネージャーで おく。リポジトリには いれない）。
  この ファイルは update.php が GitHub の main から とってきて いれかえる。
  きろくは ウェブに 見えない ばしょ（ホームの game/teru-rank-data/。だめなら この フォルダの data/ を .htaccess で とじる）。
  データベースは つかわず JSON ファイル（ライトプランでも うごく ように）。
*/
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');
header('Cache-Control: no-store');
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'OPTIONS') { http_response_code(204); exit; }

const TOP_N = 30;
const MODES = ['normal', 'akoo'];

function out($a, $code = 200) { http_response_code($code); echo json_encode($a, JSON_UNESCAPED_UNICODE); exit; }

function data_dir() {
  static $d = null;
  if ($d !== null) return $d;
  $cands = [dirname(__DIR__, 2) . '/game/teru-rank-data', __DIR__ . '/data'];
  foreach ($cands as $c) {
    if (!is_dir($c)) @mkdir($c, 0700, true);
    if (is_dir($c) && is_writable($c)) {
      if (strpos($c, __DIR__) === 0 && !file_exists("$c/.htaccess")) {
        @file_put_contents("$c/.htaccess", "<IfModule mod_authz_core.c>\nRequire all denied\n</IfModule>\n<IfModule !mod_authz_core.c>\nOrder allow,deny\nDeny from all\n</IfModule>\n");
      }
      if (!is_dir("$c/rp")) @mkdir("$c/rp", 0700);
      return $d = $c;
    }
  }
  out(['ok' => false, 'err' => 'nodir'], 500);
}

function cfg_key() {
  $f = __DIR__ . '/config.php';
  if (!is_file($f)) return '';
  $c = include $f;
  return is_array($c) && isset($c['key']) ? (string)$c['key'] : '';
}

function key_ok($k) {
  $real = cfg_key();
  return $real !== '' && is_string($k) && hash_equals($real, $k);
}

function rid_ok($r) { return is_string($r) && preg_match('/^[a-z0-9]{4,32}$/', $r); }

// ランキングを よむ（ファイルを ロックして よみかき）
function with_rank($mode, $fn) {
  $f = data_dir() . "/rank-$mode.json";
  $h = fopen($f, 'c+');
  if (!$h) out(['ok' => false, 'err' => 'io'], 500);
  flock($h, LOCK_EX);
  $raw = stream_get_contents($h);
  $list = json_decode($raw ?: '[]', true);
  if (!is_array($list)) $list = [];
  $res = $fn($list);
  if (isset($res['save'])) {
    ftruncate($h, 0); rewind($h);
    fwrite($h, json_encode($res['save'], JSON_UNESCAPED_UNICODE));
    fflush($h);
  }
  flock($h, LOCK_UN); fclose($h);
  return $res;
}

function clean_name($n) {
  $n = is_string($n) ? $n : '';
  $n = preg_replace('/[\x00-\x1F\x7F]/u', '', $n);
  $n = trim(preg_replace('/\s+/u', ' ', $n ?? ''));
  if (function_exists('mb_substr')) $n = mb_substr($n, 0, 10, 'UTF-8');
  else $n = preg_replace('/^(.{0,10}).*$/us', '$1', $n);
  return $n;
}

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

if ($method === 'GET') {
  if (isset($_GET['replay'])) {
    $r = $_GET['replay'];
    if (!rid_ok($r)) out(['ok' => false, 'err' => 'rid'], 400);
    $f = data_dir() . "/rp/$r.json";
    if (!is_file($f)) out(['ok' => false, 'err' => 'none'], 404);
    $rec = json_decode(file_get_contents($f), true);
    out(['ok' => true, 'rec' => $rec]);
  }
  $mode = $_GET['mode'] ?? 'normal';
  if (!in_array($mode, MODES, true)) out(['ok' => false, 'err' => 'mode'], 400);
  $res = with_rank($mode, function ($list) { return ['list' => $list]; });
  out(['ok' => true, 'mode' => $mode, 'list' => $res['list']]);
}

if ($method !== 'POST') out(['ok' => false, 'err' => 'method'], 405);

$body = file_get_contents('php://input', false, null, 0, 400000);
if (strlen($body) >= 400000) out(['ok' => false, 'err' => 'big'], 413);
$q = json_decode($body, true);
if (!is_array($q)) out(['ok' => false, 'err' => 'json'], 400);
if (!key_ok($q['key'] ?? null)) out(['ok' => false, 'err' => 'key'], 403);

$op = $q['op'] ?? '';
if ($op === 'check') out(['ok' => true]);
if ($op === 'del') {
  $mode = $q['mode'] ?? '';
  if (!in_array($mode, MODES, true)) out(['ok' => false, 'err' => 'mode'], 400);
  $name = clean_name($q['name'] ?? '');
  if ($name === '') out(['ok' => false, 'err' => 'name'], 400);
  $res = with_rank($mode, function ($list) use ($name) {
    $keep = []; $gone = [];
    foreach ($list as $e) { if (($e['name'] ?? '') === $name) $gone[] = $e; else $keep[] = $e; }
    return $gone ? ['save' => $keep, 'gone' => $gone] : ['gone' => []];
  });
  foreach ($res['gone'] as $e) if (rid_ok($e['rid'] ?? '')) @unlink(data_dir() . "/rp/{$e['rid']}.json");
  out(['ok' => true, 'n' => count($res['gone'])]);
}
if ($op !== 'add') out(['ok' => false, 'err' => 'op'], 400);

$mode = $q['mode'] ?? '';
if (!in_array($mode, MODES, true)) out(['ok' => false, 'err' => 'mode'], 400);
$name = clean_name($q['name'] ?? '');
if ($name === '') out(['ok' => false, 'err' => 'name'], 400);
$s = $q['s'] ?? null; $k = $q['k'] ?? 0;
if (!is_int($s) || $s <= 0 || $s > 100000000) out(['ok' => false, 'err' => 'score'], 400);
if (!is_int($k) || $k < 0 || $k > 999) out(['ok' => false, 'err' => 'kos'], 400);
$id = is_string($q['id'] ?? null) && preg_match('/^[a-z]{1,16}$/', $q['id']) ? $q['id'] : '';
$d = is_string($q['d'] ?? null) && preg_match('#^\d{4}/\d{1,2}/\d{1,2}$#', $q['d']) ? $q['d'] : date('Y/n/j');
$rid = $q['rid'] ?? '';
if (!rid_ok($rid)) out(['ok' => false, 'err' => 'rid'], 400);
$rec = $q['rec'] ?? null;
$hasRec = is_array($rec) && isset($rec['ev']) && is_array($rec['ev']);

$entry = ['name' => $name, 's' => $s, 'k' => $k, 'id' => $id, 'd' => $d, 'rid' => $rid, 'rp' => $hasRec ? 1 : 0];
// 1人（ニックネーム）に つき 1つ。その人の いちばん いい スコアだけ のこす
$res = with_rank($mode, function ($list) use ($entry) {
  foreach ($list as $e) if (($e['rid'] ?? '') === $entry['rid']) return ['place' => 0, 'dup' => 1];
  $mine = []; $rest = [];
  foreach ($list as $e) { if (($e['name'] ?? '') === $entry['name']) $mine[] = $e; else $rest[] = $e; }
  $best = null;
  foreach ($mine as $e) if ($best === null || $e['s'] > $best['s']) $best = $e;
  $better = $best === null || $entry['s'] > $best['s'];
  $keep = $better ? $entry : $best;
  $drop = [];
  foreach ($mine as $e) if ($e !== $keep) $drop[] = $e;
  $rest[] = $keep;
  usort($rest, function ($a, $b) { return $b['s'] <=> $a['s']; });
  $drop = array_merge($drop, array_slice($rest, TOP_N));
  $rest = array_slice($rest, 0, TOP_N);
  $place = 0;
  if ($better) foreach ($rest as $i => $e) if ($e['rid'] === $entry['rid']) $place = $i + 1;
  return ['save' => $rest, 'place' => $place, 'drop' => $drop];
});
// リプレイは ランキングに いる あいだだけ とっておく
$dir = data_dir() . '/rp';
if (!empty($res['place']) && $hasRec) @file_put_contents("$dir/$rid.json", json_encode($rec, JSON_UNESCAPED_UNICODE));
foreach (($res['drop'] ?? []) as $e) if (rid_ok($e['rid'] ?? '')) @unlink("$dir/{$e['rid']}.json");
out(['ok' => true, 'place' => $res['place'] ?? 0]);
