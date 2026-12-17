#!/bin/sh
# Añade los permisos de ubicación tras "npx cap add android" / "npx cap add ios". Se puede ejecutar varias veces.
set -e
M=android/app/src/main/AndroidManifest.xml
if [ -f "$M" ] && ! grep -q ACCESS_FINE_LOCATION "$M"; then
  sed -i.bak 's#</manifest>#    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />\n    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />\n    <uses-feature android:name="android.hardware.location.gps" android:required="false" />\n    <uses-permission android:name="android.permission.SCHEDULE_EXACT_ALARM" />\n</manifest>#' "$M" && rm -f "$M.bak"
  echo "Android: permisos de ubicación añadidos"
fi
P=ios/App/App/Info.plist
if [ -f "$P" ] && ! grep -q NSLocationWhenInUseUsageDescription "$P"; then
  /usr/libexec/PlistBuddy -c "Add :NSLocationWhenInUseUsageDescription string 'Para mostrarte dónde estás en el mapa, las paradas más cercanas y cómo llegar andando hasta ellas.'" "$P"
  echo "iOS: texto de permiso de ubicación añadido"
fi
