-- Exécute domoticz/jourtempo.lua hors de Domoticz, avec une heure imposée (TZ=Europe/Paris).
-- lua tests/domoticz.lua : rejoue les scénarios et affiche « ok » ou l'écart.
local vrai_time, vrai_date = os.time, os.date
local fixe
os.time = function(t) if t == nil then return fixe end return vrai_time(t) end
os.date = function(f, t) return vrai_date(f, t or fixe) end

local script = dofile('domoticz/jourtempo.lua')
local requetes = 0
local appareils = {}
local function appareil(nom)
  appareils[nom] = appareils[nom] or { text = '', updateText = function(self, t) end }
  local a = appareils[nom]
  a.updateText = function(t) a.text = t end
  return a
end
local domoticz = {
  data = { tempo = {} }, LOG_ERROR = 1, LOG_INFO = 2,
  log = function() end,
  devices = function(nom) return appareil(nom) end,
  openURL = function() requetes = requetes + 1 end,
}
local function passer(epoque, item)
  fixe = epoque
  local t = os.date('*t')
  domoticz.time = { hour = t.hour, minutes = t.min }
  script.execute(domoticz, item or { isTimer = true })
  return appareils["Tempo aujourd'hui"].text, appareils['Tempo demain'].text
end
-- 18/12/2026 : fichier réécrit après minuit (aujourdhui = le 18), facturé : le 17 jusqu'à 6 h.
local reponse = { isHTTPResponse = true, ok = true, isJSON = true, json = {
  perime_apres = '2026-12-18T12:00:00+01:00', collecte_le = '2026-12-18T00:01:00+01:00',
  calendrier = { ['2026-12-16'] = 'blanc', ['2026-12-17'] = 'blanc', ['2026-12-18'] = 'bleu' } } }
local ete = { isHTTPResponse = true, ok = true, isJSON = true, json = {
  perime_apres = '2027-03-29T12:00:00+02:00', calendrier = { ['2027-03-27'] = 'bleu', ['2027-03-28'] = 'blanc' } } }
local echecs = 0
local function verifier(nom, a, b, attendu_a, attendu_b)
  if a ~= attendu_a or b ~= attendu_b then
    echecs = echecs + 1
    print(('FAUX %s : %s / %s au lieu de %s / %s'):format(nom, a, b, attendu_a, attendu_b))
  end
end
-- Instant UTC d'une heure 'AAAA-MM-JJTHH:MM' donnée en UTC (vérifié par os.date('!…'), indépendant du script).
local function H(iso)
  local y, m, d, h, mi = iso:match('(%d+)-(%d+)-(%d+)T(%d+):(%d+)')
  y, m, d, h, mi = tonumber(y), tonumber(m), tonumber(d), tonumber(h), tonumber(mi)
  local yy = m <= 2 and y - 1 or y
  local ere = math.floor(yy / 400)
  local an = yy - ere * 400
  local jour_an = math.floor((153 * ((m + 9) % 12) + 2) / 5) + d - 1
  local e = (ere * 146097 + an * 365 + math.floor(an / 4) - math.floor(an / 100) + jour_an - 719468) * 86400 + h * 3600 + mi * 60
  assert(vrai_date('!%Y-%m-%dT%H:%M', e) == iso, 'H(' .. iso .. ')')
  return e
end
local cas = {
  { 'réponse lue à 00:05', '2026-12-17T23:05', reponse, 'Blanc', 'Bleu' },
  { '05:59', '2026-12-18T04:59', nil, 'Blanc', 'Bleu' },
  { '06:00, sans nouvelle requête', '2026-12-18T05:00', nil, 'Bleu', 'Inconnu' },
  { '11:59', '2026-12-18T10:59', nil, 'Bleu', 'Inconnu' },
  { 'calendrier vide reçu à 11:10 : ignoré', '2026-12-18T10:10', { isHTTPResponse = true, ok = true, isJSON = true,
      json = { perime_apres = '2026-12-19T12:00:00+01:00', calendrier = {} } }, 'Bleu', 'Inconnu' },
  { 'échéance impossible (11:59:99) : ignorée', '2026-12-18T10:20', { isHTTPResponse = true, ok = true, isJSON = true,
      json = { perime_apres = '2026-12-18T11:59:99+01:00', calendrier = { ['2026-12-18'] = 'rouge' } } }, 'Bleu', 'Inconnu' },
  { 'relevé plus ancien reçu à 11:30 : ignoré', '2026-12-18T10:30', { isHTTPResponse = true, ok = true, isJSON = true,
      json = { perime_apres = '2026-12-18T12:00:00+01:00', collecte_le = '2026-12-16T11:00:00+01:00',
               calendrier = { ['2026-12-18'] = 'rouge' } } }, 'Bleu', 'Inconnu' },
  { '12:00, périmé', '2026-12-18T11:00', nil, 'Inconnu', 'Inconnu' },
  { '28/03/2027 05:59 (heure d été)', '2027-03-28T03:59', ete, 'Bleu', 'Blanc' },
  { '28/03/2027 06:30', '2027-03-28T04:30', nil, 'Blanc', 'Inconnu' },
}
local avant = requetes
for _, c in ipairs(cas) do
  local a, b = passer(H(c[2]), c[3])
  verifier(c[1], a, b, c[4], c[5])
end
-- 7 passages : relevés seulement à 6 h et 11 h 10 (aucun ici à la minute pile, sauf 06:00).
if requetes - avant > 2 then echecs = echecs + 1; print('trop de requêtes : ' .. (requetes - avant)) end
print(echecs == 0 and 'ok' or ('échecs : ' .. echecs))
os.exit(echecs == 0 and 0 or 1)
