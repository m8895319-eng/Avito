import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'ru.avito.dealfinder',
  appName: 'AVITO AI DEAL FINDER',
  webDir: 'dist',
  server: {
    // В Android-приложении укажите URL backend в экране подключения.
    // HTTPS предпочтителен; cleartext разрешён для личной локальной сети.
    androidScheme: 'https',
    cleartext: true,
  },
  android: {
    allowMixedContent: true,
  },
}

export default config
