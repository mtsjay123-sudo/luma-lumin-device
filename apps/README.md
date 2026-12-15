# Luma on a phone, as an app

Two small apps, one for iPhone and one for Android. Each is a window onto the Luma at home: it opens the phone screen
the lamp already serves (`src/luma/control/web/phone/`), so everything the phone can do today is in the app the day it
builds, and a change to the lamp's phone screen needs no new app.

**Neither has been built or run.** They were written on a machine with no Xcode and no Android SDK. Treat every line as
unproven until the first build; expect small fixes.

## What each app does

1. Opens `https://luma.local:8096/` (the lamp on the home Wi-Fi). The address can be changed in the app, and a pairing
   link from the computer app (`https://…:8096/#pair=…`) can be pasted in.
2. The lamp's certificate is its own, so no phone trusts it by itself. The app remembers the certificate it saw the
   first time and, from then on, talks only to a lamp that shows the same one. "Forget this Luma" clears it.
3. Pairing is the lamp's own: the phone screen asks for the code Luma says out loud.

The lamp answers at `luma.local` when its own name is `luma` (set once on the lamp with
`sudo hostnamectl set-hostname luma`; its Linux announces that name on the Wi-Fi by itself). Not checked on a lamp. On
Android that name needs Android 12 or newer; on older phones type the lamp's number address instead.

Nothing else is in them: no account, no analytics, no other host. Away from home (through Luma Cloud) isn't in these
apps yet; that waits on the relay's database.

## iPhone (`ios/Luma/`)

Needs a Mac with Xcode. Running it on your own iPhone is free with an Apple ID. The App Store and TestFlight need the
Apple Developer Program ($99 a year).

1. Xcode, File, New, Project, iOS App. Name it `Luma`, interface SwiftUI, language Swift.
2. Replace the two Swift files Xcode made with `LumaApp.swift` and `LumaView.swift` from this folder.
3. In the target's Info tab add the two keys listed in `Info.plist.txt`.
4. Plug in the iPhone, pick it as the destination, press Run.

## Android (`android/`)

Open the `android` folder in Android Studio and press Run. It needs Android 10 or newer.
Google Play looks hard at apps that accept a certificate it doesn't know; this one accepts only the one it remembered, which is the usual answer, but expect the question at review.

## Membership

The phone screen already shows the plan and how many texts are used. Where the membership is paid for inside a store
app is a decision for the owner: Apple and Google take a share of anything bought inside an app, and each has its own
rules about pointing people to a web checkout. That has to be settled before either app is sent for review.
