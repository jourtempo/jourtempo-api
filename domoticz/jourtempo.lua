-- Domoticz (dzVents) : couleur Tempo (API gratuite Jour Tempo, données RTE). Doc : https://jourtempo.fr/api/
-- Prérequis : deux capteurs virtuels de type « Texte » (Matériel > Dummy) nommés « Tempo aujourd'hui » et « Tempo demain ».
-- À créer dans Configuration > Plus d'options > Événements > dzVents. Domoticz doit être à l'heure de Paris.
-- Le jour Tempo va de 6 h à 6 h : le relevé de 6 h pile change « aujourd'hui » au bon moment ; aucun relevé la nuit,
-- donc « aujourd'hui » reste la couleur facturée jusqu'à 6 h (l'API, elle, change de date peu après minuit).
return {
  on = {
    timer = { 'at 06:00', 'at 11:10', 'at 12:10', 'at 13:10', 'at 18:10' },  -- 6 h pile : début du jour Tempo
    httpResponses = { 'jourtempo' }
  },
  logging = { marker = 'jourtempo' },
  execute = function(domoticz, item)
    if item.isTimer then
      domoticz.openURL({ url = 'https://jourtempo.fr/api/v1/tempo.json', method = 'GET', callback = 'jourtempo' })
    elseif item.isHTTPResponse then
      if item.ok and item.isJSON then
        local tempo = item.json
        domoticz.devices("Tempo aujourd'hui").updateText(tempo.aujourdhui.libelle)
        domoticz.devices('Tempo demain').updateText(tempo.demain.libelle)
        domoticz.log('demain ' .. tempo.demain.code, domoticz.LOG_INFO)
      else
        domoticz.log('pas de réponse (' .. tostring(item.statusCode) .. '), valeurs gardées', domoticz.LOG_ERROR)
      end
    end
  end
}
