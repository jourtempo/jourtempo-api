-- Domoticz (dzVents) : couleur Tempo facturée (API gratuite Jour Tempo, données RTE). Doc : https://jourtempo.fr/api/
-- Prérequis : deux capteurs virtuels de type « Texte » (Matériel > Dummy) nommés « Tempo aujourd'hui » et « Tempo demain ».
-- À créer dans Configuration > Plus d'options > Événements > dzVents. Domoticz doit être à l'heure de Paris.
-- Le jour Tempo va de 6 h à 6 h : entre minuit et 6 h, on facture encore la couleur de la veille. L'API change de date
-- peu après minuit : le script garde le calendrier de la saison et recalcule les couleurs chaque minute, sans requête
-- (elles changent à 6 h). Au-delà de perime_apres, ou sans donnée valable : « Inconnu ».
local URL = 'https://jourtempo.fr/api/v1/tempo.json'
local LIBELLES = { bleu = 'Bleu', blanc = 'Blanc', rouge = 'Rouge' }

-- Instant (secondes depuis 1970, UTC) d'une date ISO avec fuseau, comme 2026-12-18T12:00:00+01:00 ; nil sinon.
local function instant(iso)
  if type(iso) ~= 'string' then return nil end
  local a, mo, j, h, mi, s, signe, oh, om =
    iso:match('^(%d%d%d%d)%-(%d%d)%-(%d%d)T(%d%d):(%d%d):(%d%d)([%+%-])(%d%d):(%d%d)$')
  if not a then return nil end
  local y, m, d = tonumber(a), tonumber(mo), tonumber(j)
  local jours_du_mois = { 31, (y % 4 == 0 and (y % 100 ~= 0 or y % 400 == 0)) and 29 or 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 }
  if m < 1 or m > 12 or d < 1 or d > jours_du_mois[m] or tonumber(h) > 23 or tonumber(mi) > 59 or tonumber(s) > 59
    or tonumber(oh) > 14 or tonumber(om) > 59 then
    return nil
  end
  if m <= 2 then y = y - 1 end -- jours depuis le 1er janvier 1970 (calendrier grégorien)
  local ere = math.floor(y / 400)
  local an = y - ere * 400
  local jour_an = math.floor((153 * ((m + 9) % 12) + 2) / 5) + d - 1
  local jours = ere * 146097 + an * 365 + math.floor(an / 4) - math.floor(an / 100) + jour_an - 719468
  local decalage = (tonumber(oh) * 3600 + tonumber(om) * 60) * (signe == '-' and -1 or 1)
  return jours * 86400 + tonumber(h) * 3600 + tonumber(mi) * 60 + tonumber(s) - decalage
end

-- Date (AAAA-MM-JJ) du jour Tempo facturé, plus `decalage` jours, à l'heure locale (Paris).
local function jourFacture(decalage)
  local t = os.date('*t')
  local midi = os.time({ year = t.year, month = t.month, day = t.day, hour = 12 }) -- midi : à l'abri du changement d'heure
  if t.hour < 6 then midi = midi - 86400 end
  return os.date('%Y-%m-%d', midi + 86400 * decalage)
end

return {
  on = {
    timer = { 'every minute' },
    httpResponses = { 'jourtempo' }
  },
  data = { tempo = { initial = {} } },
  logging = { marker = 'jourtempo' },
  execute = function(domoticz, item)
    if item.isHTTPResponse then
      local json = item.json
      if item.ok and item.isJSON and type(json) == 'table' and type(json.calendrier) == 'table' then
        local fin, collecte = instant(json.perime_apres), instant(json.collecte_le)
        local garde = domoticz.data.tempo
        local plus_ancienne = garde.fin and os.time() < garde.fin and garde.collecte and collecte and collecte < garde.collecte
        -- Réponse utilisable : encore valable, la couleur du jour facturé y figure, et pas plus ancienne que celle gardée.
        if fin and os.time() < fin and LIBELLES[json.calendrier[jourFacture(0)]] and not plus_ancienne then
          domoticz.data.tempo = { calendrier = json.calendrier, fin = fin, collecte = collecte }
        else
          domoticz.log('réponse périmée ou sans date de validité : dernière donnée gardée', domoticz.LOG_ERROR)
        end
      else
        domoticz.log('pas de réponse (' .. tostring(item.statusCode) .. ') : dernière donnée gardée', domoticz.LOG_ERROR)
      end
    elseif item.isTimer then
      local h, m = domoticz.time.hour, domoticz.time.minutes
      -- Relevés à 6 h et après l'annonce de RTE (11 h 10, 12 h 10, 13 h 10, 18 h 10) : 5 requêtes par jour.
      if (h == 6 and m == 0) or (m == 10 and (h == 11 or h == 12 or h == 13 or h == 18))
        or ((not domoticz.data.tempo.fin or os.time() >= domoticz.data.tempo.fin) and m % 10 == 0) then
        -- sans donnée valable (aucune, ou périmée) : un essai toutes les 10 minutes
        domoticz.openURL({ url = URL, method = 'GET', callback = 'jourtempo', headers = { ['User-Agent'] = 'domoticz-tempo/1.0' } })
      end
    end
    -- Recalcul à chaque passage, depuis la dernière donnée valable.
    local donnees = domoticz.data.tempo
    local function couleur(decalage)
      if type(donnees.calendrier) ~= 'table' or not donnees.fin or os.time() >= donnees.fin then return 'Inconnu' end
      return LIBELLES[donnees.calendrier[jourFacture(decalage)]] or 'Inconnu'
    end
    for _, capteur in ipairs({ { "Tempo aujourd'hui", 0 }, { 'Tempo demain', 1 } }) do
      local texte = couleur(capteur[2])
      local appareil = domoticz.devices(capteur[1])
      if appareil and appareil.text ~= texte then appareil.updateText(texte) end
    end
  end
}
