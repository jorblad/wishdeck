# Changelog

## [1.10.1](https://github.com/jorblad/wishdeck/compare/v1.10.0...v1.10.1) (2027-01-02)


### 🐛 Bug Fixes

* **deps:** update dependency vue to v3.5.49 ([#258](https://github.com/jorblad/wishdeck/issues/258)) ([f6a01c6](https://github.com/jorblad/wishdeck/commit/f6a01c60406de67e4978f0551ef0f4a571831d61))
* **deps:** update dependency vue-i18n to v11.7.2 ([#250](https://github.com/jorblad/wishdeck/issues/250)) ([b3db4ab](https://github.com/jorblad/wishdeck/commit/b3db4ab27e1f5690f42b44e68c3f926704d4e2ea))
* **deps:** update dependency vue-i18n to v11.7.3 ([#254](https://github.com/jorblad/wishdeck/issues/254)) ([4f8d327](https://github.com/jorblad/wishdeck/commit/4f8d32792f8c4766fcbce52c0e054df3f509d172))
* **deps:** update dependency vue-i18n to v11.7.4 ([#260](https://github.com/jorblad/wishdeck/issues/260)) ([c3fdf14](https://github.com/jorblad/wishdeck/commit/c3fdf144e0f5fc5c3c952a5d8b1eb5eb135a2f27))

## [1.10.0](https://github.com/jorblad/wishdeck/compare/v1.9.0...v1.10.0) (2026-12-27)


### ✨ Features

* **frontend:** make the first steps clearer for new people ([#247](https://github.com/jorblad/wishdeck/issues/247)) ([98fd191](https://github.com/jorblad/wishdeck/commit/98fd191fc2417fad2633a8d293999c646ce3c05d))


### 🐛 Bug Fixes

* **auth:** check SSO sign-ins more strictly ([#244](https://github.com/jorblad/wishdeck/issues/244)) ([964e5f6](https://github.com/jorblad/wishdeck/commit/964e5f6a76993147036c2ac9104d06d88b88b528))
* **auth:** end other logins when the password changes ([#242](https://github.com/jorblad/wishdeck/issues/242)) ([0958ad1](https://github.com/jorblad/wishdeck/commit/0958ad1132b67b40d5dd5e724c48948d0397f298))
* **auth:** generate a signing key when SECRET_KEY is left at an example ([#243](https://github.com/jorblad/wishdeck/issues/243)) ([cf944ee](https://github.com/jorblad/wishdeck/commit/cf944ee0c0af7ffc280e34f8d497cebed5ee6165))
* **deps:** update dependency vue-i18n to v11.7.0 ([#239](https://github.com/jorblad/wishdeck/issues/239)) ([147879c](https://github.com/jorblad/wishdeck/commit/147879ccca907d1bb5936424ffdb4c0578b0a72d))
* **frontend:** send protective headers with every page ([#245](https://github.com/jorblad/wishdeck/issues/245)) ([e7d404a](https://github.com/jorblad/wishdeck/commit/e7d404a25f2f7af59f4181e595b04d736b438009))
* **frontend:** show error messages in the user's language ([#246](https://github.com/jorblad/wishdeck/issues/246)) ([afdca03](https://github.com/jorblad/wishdeck/commit/afdca03d5c08196930e1735da789886e13d9798a))
* **frontend:** tidy up phone layout, wording and accessibility ([#248](https://github.com/jorblad/wishdeck/issues/248)) ([8af7249](https://github.com/jorblad/wishdeck/commit/8af72491dbff8e0aef4c9c0be950fe9fb2243a73))
* **wishlists:** accept only web addresses as item links ([#241](https://github.com/jorblad/wishdeck/issues/241)) ([c24c83b](https://github.com/jorblad/wishdeck/commit/c24c83b5bf7fa34e730d3c53b4ce35f69e000c2e))
* **wishlists:** make the archive buttons for items work ([#240](https://github.com/jorblad/wishdeck/issues/240)) ([2f0b660](https://github.com/jorblad/wishdeck/commit/2f0b660155bb066bda4b35597c6fd1c0b3ee52cc))

## [1.9.0](https://github.com/jorblad/wishdeck/compare/v1.8.0...v1.9.0) (2026-12-26)


### ✨ Features

* **settings:** turn off claims everywhere and make unused settings work ([#237](https://github.com/jorblad/wishdeck/issues/237)) ([30eb988](https://github.com/jorblad/wishdeck/commit/30eb98821e4ec40991922ad800f03239522458c9))

## [1.8.0](https://github.com/jorblad/wishdeck/compare/v1.7.0...v1.8.0) (2026-12-25)


### ✨ Features

* email admins, reset passwords by email and send browser notifications ([#236](https://github.com/jorblad/wishdeck/issues/236)) ([0692f7c](https://github.com/jorblad/wishdeck/commit/0692f7c91239b7b7e892b9cd96a91457fe6973ef))
* **gift-exchange:** let organizers choose if members see all assignments ([#216](https://github.com/jorblad/wishdeck/issues/216)) ([bd2c4d9](https://github.com/jorblad/wishdeck/commit/bd2c4d90cc01ec92ef7ff155d8bdad97833f4d8e))
* **users:** tell the admin when someone registers ([#234](https://github.com/jorblad/wishdeck/issues/234)) ([d92815c](https://github.com/jorblad/wishdeck/commit/d92815c6defb0f3681bb3b9e2befe386b641f9b5))


### 🐛 Bug Fixes

* **auth:** keep active logins alive and send people to the login page ([#226](https://github.com/jorblad/wishdeck/issues/226)) ([e51a3bc](https://github.com/jorblad/wishdeck/commit/e51a3bc28e2d5d30d7087db743e8e6732e7f9c01))
* **auth:** pause logins after repeated wrong passwords ([#223](https://github.com/jorblad/wishdeck/issues/223)) ([8035743](https://github.com/jorblad/wishdeck/commit/8035743de53020987ac875997884b52266aff0f4))
* **auth:** save a new account before the push message is sent ([#235](https://github.com/jorblad/wishdeck/issues/235)) ([8c9c68a](https://github.com/jorblad/wishdeck/commit/8c9c68a4a430b03d1e5b36370f118287ce1449ec))
* **auth:** show sign-in errors and let users change their password ([#219](https://github.com/jorblad/wishdeck/issues/219)) ([477c856](https://github.com/jorblad/wishdeck/commit/477c8568d3ac5e889d5cea45cb81f24fe043021a))
* **deps:** update dependency vue to v3.5.48 ([#206](https://github.com/jorblad/wishdeck/issues/206)) ([d2cbea9](https://github.com/jorblad/wishdeck/commit/d2cbea96460363898da5f2361c36e85518475a03))
* **deps:** update dependency vue-i18n to v11.5.3 ([#210](https://github.com/jorblad/wishdeck/issues/210)) ([bf2802c](https://github.com/jorblad/wishdeck/commit/bf2802c959416856e7bc557cd860cf8780e563e9))
* **deps:** update dependency vue-i18n to v11.6.0 ([#214](https://github.com/jorblad/wishdeck/issues/214)) ([1797c76](https://github.com/jorblad/wishdeck/commit/1797c76c88347efd92e4dd50eea415f04652d57e))
* **deps:** update dependency vue-router to v5.7.6 ([#208](https://github.com/jorblad/wishdeck/issues/208)) ([572dbd4](https://github.com/jorblad/wishdeck/commit/572dbd4c1b40baa01cbb694d6da3d9fe153fd0a8))
* **deps:** update dependency vue-router to v5.7.7 ([#215](https://github.com/jorblad/wishdeck/issues/215)) ([94e0518](https://github.com/jorblad/wishdeck/commit/94e051801d2eb53ab7945f0881d583bd755b9872))
* **deps:** update frontend dependencies ([#204](https://github.com/jorblad/wishdeck/issues/204)) ([8be4466](https://github.com/jorblad/wishdeck/commit/8be446607962495b3654bd203c72ef8a9af37c18))
* **deps:** update frontend dependencies ([#211](https://github.com/jorblad/wishdeck/issues/211)) ([d5d73fc](https://github.com/jorblad/wishdeck/commit/d5d73fc026c4b2de821064008aa07ad0ced4a834))
* **gift-exchange:** keep existing draws secret after an upgrade ([#233](https://github.com/jorblad/wishdeck/issues/233)) ([d4585fe](https://github.com/jorblad/wishdeck/commit/d4585feac9785324b7db594d5fd69b4e8bcf9fb2))
* **gift-exchange:** keep the draw right when members change ([#227](https://github.com/jorblad/wishdeck/issues/227)) ([0851604](https://github.com/jorblad/wishdeck/commit/085160481efc6e4d375e6f9e87ba936d42c7293c))
* **gift-exchange:** keep the draw visible after New Year and warn before redrawing ([#222](https://github.com/jorblad/wishdeck/issues/222)) ([c58d2c5](https://github.com/jorblad/wishdeck/commit/c58d2c55ee0c9670e113afbcb1ec45b75abf0495))
* **gift-exchange:** protect people and open private lists to their giver ([#221](https://github.com/jorblad/wishdeck/issues/221)) ([b520ffc](https://github.com/jorblad/wishdeck/commit/b520ffc89e62e9bf25109cc8e200509a75cfbac3))
* **gift-exchange:** stop impossible draws from freezing the server ([#220](https://github.com/jorblad/wishdeck/issues/220)) ([dbe5b3a](https://github.com/jorblad/wishdeck/commit/dbe5b3aefa163644542eb45c034d7014cfde3e7e))
* **users:** keep gift groups when an organizer's account is deleted ([#228](https://github.com/jorblad/wishdeck/issues/228)) ([87a365c](https://github.com/jorblad/wishdeck/commit/87a365cb27a25715a9a34317624fd9003942b7a9))
* **utils:** only fetch public links for signed-in users ([#225](https://github.com/jorblad/wishdeck/issues/225)) ([389f47b](https://github.com/jorblad/wishdeck/commit/389f47ba97626655e84c55cff357f89e9a89310d))
* **wishlists:** hide claims from the recipient and let claimers undo them ([#218](https://github.com/jorblad/wishdeck/issues/218)) ([a44319a](https://github.com/jorblad/wishdeck/commit/a44319a96c554a0334e47f832896670f234c1b86))
* **wishlists:** keep the scroll position when a list reloads ([#229](https://github.com/jorblad/wishdeck/issues/229)) ([a82ce06](https://github.com/jorblad/wishdeck/commit/a82ce06643f565d31c2784619705921f3bdd2da7))
* **wishlists:** let givers release abandoned claims ([#230](https://github.com/jorblad/wishdeck/issues/230)) ([440e144](https://github.com/jorblad/wishdeck/commit/440e144f26cc813e519c96caad045c1e1ac7b431))
* **wishlists:** sort lists by age and hide emails in the public directory ([#224](https://github.com/jorblad/wishdeck/issues/224)) ([3627b56](https://github.com/jorblad/wishdeck/commit/3627b562b52189c76a140fe669ed99d60b22e1c0))
* **wishlists:** stop deleting archived items when a list is viewed ([#217](https://github.com/jorblad/wishdeck/issues/217)) ([995da0a](https://github.com/jorblad/wishdeck/commit/995da0acdbcc1dbaf434355c1b6fb39ecd093060))
* **wishlists:** tell givers when a claimed item is deleted ([#231](https://github.com/jorblad/wishdeck/issues/231)) ([e4195aa](https://github.com/jorblad/wishdeck/commit/e4195aa772baead25a262332ba423d8d9109a302))

## [1.7.0](https://github.com/jorblad/wishdeck/compare/v1.6.0...v1.7.0) (2026-12-17)


### ✨ Features

* **wishlists:** label actions on desktop, icons on phones ([#173](https://github.com/jorblad/wishdeck/issues/173)) ([67e9c8e](https://github.com/jorblad/wishdeck/commit/67e9c8ee8fdf83fe6be410b91f2d57b8c1781cc9))


### 🐛 Bug Fixes

* **deps:** update dependency vue to v3.5.47 ([#180](https://github.com/jorblad/wishdeck/issues/180)) ([814fa53](https://github.com/jorblad/wishdeck/commit/814fa536d04346d8d29135aa8c7fe0a8067fa7d4))
* **deps:** update dependency vue-i18n to v11.4.25 ([#177](https://github.com/jorblad/wishdeck/issues/177)) ([276ec94](https://github.com/jorblad/wishdeck/commit/276ec94a54c1574415541b69e3e94e2261a503dc))
* **deps:** update dependency vue-i18n to v11.4.26 ([#186](https://github.com/jorblad/wishdeck/issues/186)) ([f6527a7](https://github.com/jorblad/wishdeck/commit/f6527a7e1046ff2f0882d5ddda7e83c3f611afed))
* **deps:** update dependency vue-i18n to v11.4.27 ([#189](https://github.com/jorblad/wishdeck/issues/189)) ([861aa45](https://github.com/jorblad/wishdeck/commit/861aa45dd3d3a03b333390530f2d335269721fa6))
* **deps:** update dependency vue-i18n to v11.5.0 ([#196](https://github.com/jorblad/wishdeck/issues/196)) ([12cbcae](https://github.com/jorblad/wishdeck/commit/12cbcae00f2739080cb8c89fd5a3aa8c660958a2))
* **deps:** update dependency vue-i18n to v11.5.1 ([#198](https://github.com/jorblad/wishdeck/issues/198)) ([b351565](https://github.com/jorblad/wishdeck/commit/b35156599ea201ebcc197a515f433d7d17cb5377))
* **deps:** update dependency vue-i18n to v11.5.2 ([#199](https://github.com/jorblad/wishdeck/issues/199)) ([3b7481c](https://github.com/jorblad/wishdeck/commit/3b7481c9c8d5c40f2d683ede30c4ce7ae1245785))
* **deps:** update dependency vue-router to v5.6.0 ([#176](https://github.com/jorblad/wishdeck/issues/176)) ([62b9b88](https://github.com/jorblad/wishdeck/commit/62b9b88fde22724a0fb93b8b155a715880f13ad5))
* **deps:** update frontend dependencies ([#178](https://github.com/jorblad/wishdeck/issues/178)) ([8863065](https://github.com/jorblad/wishdeck/commit/8863065a745a2a90cc1576ee0531029dda20d2e2))
* **deps:** update frontend dependencies ([#191](https://github.com/jorblad/wishdeck/issues/191)) ([d22c3f2](https://github.com/jorblad/wishdeck/commit/d22c3f20d2b630d98725c171e36d50cdab747c40))
* **deps:** update frontend dependencies ([#193](https://github.com/jorblad/wishdeck/issues/193)) ([7958960](https://github.com/jorblad/wishdeck/commit/795896021dd859763f53e1af2fd8d0b7d365537a))
* **deps:** update frontend dependencies ([#200](https://github.com/jorblad/wishdeck/issues/200)) ([7c94396](https://github.com/jorblad/wishdeck/commit/7c94396d946b90cd58f761176b8f8c5543f31ea1))

## [1.6.0](https://github.com/jorblad/wishdeck/compare/v1.5.1...v1.6.0) (2026-11-30)


### ✨ Features

* **settings:** add global item claims switch ([#171](https://github.com/jorblad/wishdeck/issues/171)) ([71b9203](https://github.com/jorblad/wishdeck/commit/71b920334a9ac3f21a075d16f9a01eb6b7d6f6bf))

## [1.5.1](https://github.com/jorblad/wishdeck/compare/v1.5.0...v1.5.1) (2026-11-30)


### 🐛 Bug Fixes

* **wishlists:** require ownership or share to access wishlists ([#168](https://github.com/jorblad/wishdeck/issues/168)) ([ad5f106](https://github.com/jorblad/wishdeck/commit/ad5f106a09ef40cc7523407563c38a7f03ce693c))

## [1.5.0](https://github.com/jorblad/wishdeck/compare/v1.4.2...v1.5.0) (2026-11-30)


### ✨ Features

* **wishlists:** make editing discoverable on shared wishlists ([#167](https://github.com/jorblad/wishdeck/issues/167)) ([3d42fe9](https://github.com/jorblad/wishdeck/commit/3d42fe985196fac70fead97ebeae47d5fea39393))


### 🐛 Bug Fixes

* **deps:** update dependency axios to v1.21.0 ([bf3b556](https://github.com/jorblad/wishdeck/commit/bf3b556a8ed2c30855f709d2aefd5952e45379fa))
* **deps:** update dependency axios to v1.21.0 ([65ac1fe](https://github.com/jorblad/wishdeck/commit/65ac1fe02570bfafbd97d8f8310b90b07e5d7f64))
* **deps:** update dependency quasar to v2.35.5 ([#149](https://github.com/jorblad/wishdeck/issues/149)) ([884415c](https://github.com/jorblad/wishdeck/commit/884415cbc733e0f7ffbf50c0cbbb2134ab915a82))
* **deps:** update dependency quasar to v2.35.6 ([#157](https://github.com/jorblad/wishdeck/issues/157)) ([5805f3f](https://github.com/jorblad/wishdeck/commit/5805f3fc9a0d25a5598bff5deb0311bd09f9b160))
* **deps:** update dependency vue to v3.5.45 ([#130](https://github.com/jorblad/wishdeck/issues/130)) ([cbeac8f](https://github.com/jorblad/wishdeck/commit/cbeac8fc69db2877e814b1ad2df49722fc7424a8))
* **deps:** update dependency vue-i18n to v11.4.17 ([6639b02](https://github.com/jorblad/wishdeck/commit/6639b023f4edf87e83b01b18e641c25da0b91b5c))
* **deps:** update dependency vue-i18n to v11.4.17 ([c9ab1c9](https://github.com/jorblad/wishdeck/commit/c9ab1c9d1a8d2c6a9eb17faf102aacd784a3928a))
* **deps:** update dependency vue-i18n to v11.4.18 ([#127](https://github.com/jorblad/wishdeck/issues/127)) ([4576495](https://github.com/jorblad/wishdeck/commit/4576495f5ad37f7419dfdfa5de45d071409a6e8a))
* **deps:** update dependency vue-i18n to v11.4.20 ([#143](https://github.com/jorblad/wishdeck/issues/143)) ([98e4493](https://github.com/jorblad/wishdeck/commit/98e4493d9fb68227df03525968a90ff7ffab118a))
* **deps:** update dependency vue-i18n to v11.4.21 ([#148](https://github.com/jorblad/wishdeck/issues/148)) ([43d7254](https://github.com/jorblad/wishdeck/commit/43d72547f67542228bfbe7d0c84c98af02f0fe10))
* **deps:** update dependency vue-i18n to v11.4.22 ([#151](https://github.com/jorblad/wishdeck/issues/151)) ([2d42420](https://github.com/jorblad/wishdeck/commit/2d42420026297702b0a3fe56d1271f956e2416ab))
* **deps:** update dependency vue-router to v5.5.0 ([#135](https://github.com/jorblad/wishdeck/issues/135)) ([3deca06](https://github.com/jorblad/wishdeck/commit/3deca06b785e5971060bdb6704d32e6c31627ad1))
* **deps:** update dependency vue-router to v5.5.1 ([#142](https://github.com/jorblad/wishdeck/issues/142)) ([f8eb1e0](https://github.com/jorblad/wishdeck/commit/f8eb1e0705b172a9858f4933b9bbe6cf018bca6a))
* **deps:** update frontend dependencies ([#133](https://github.com/jorblad/wishdeck/issues/133)) ([ea05af9](https://github.com/jorblad/wishdeck/commit/ea05af903cd9ef78e5c4fa35755e9b387eb8ff35))
* **deps:** update frontend dependencies ([#138](https://github.com/jorblad/wishdeck/issues/138)) ([f401822](https://github.com/jorblad/wishdeck/commit/f401822cdeedccbec01af0376315a7d9ba240790))
* **deps:** update frontend dependencies ([#156](https://github.com/jorblad/wishdeck/issues/156)) ([66f5f76](https://github.com/jorblad/wishdeck/commit/66f5f766c6a2b20d07907d2b6e7868d5e16802f5))
* **deps:** update frontend dependencies ([#162](https://github.com/jorblad/wishdeck/issues/162)) ([247bfbe](https://github.com/jorblad/wishdeck/commit/247bfbe229b592ac769950f4d5385cc3dfb0e84c))
* **deps:** update frontend dependencies ([#164](https://github.com/jorblad/wishdeck/issues/164)) ([e90dc79](https://github.com/jorblad/wishdeck/commit/e90dc791e91203e9c29b4e6f3860abde89e46aa4))

## [1.4.2](https://github.com/jorblad/wishdeck/compare/v1.4.1...v1.4.2) (2026-10-22)


### 🐛 Bug Fixes

* **layout:** only highlight overview on exact home route ([bae7f76](https://github.com/jorblad/wishdeck/commit/bae7f76523e84c23eba567faa4c08a53efddfe2a))
* **layout:** only highlight overview on exact home route ([247fe7c](https://github.com/jorblad/wishdeck/commit/247fe7cbedfc91b4265dc68454ec8a4ab613dccb))

## [1.4.1](https://github.com/jorblad/wishdeck/compare/v1.4.0...v1.4.1) (2026-10-22)


### 🐛 Bug Fixes

* **layout:** keep active menu item visible in drawer ([c96b2a4](https://github.com/jorblad/wishdeck/commit/c96b2a4d189b51ca01cb225f721af02f7b73830c))
* **layout:** keep active menu item visible in drawer ([1eea040](https://github.com/jorblad/wishdeck/commit/1eea040837055ee02e95c32cd3119dcd88c9ba3c))

## [1.4.0](https://github.com/jorblad/wishdeck/compare/v1.3.5...v1.4.0) (2026-10-21)


### ✨ Features

* **navigation:** close mobile drawer after navigation ([1c9d405](https://github.com/jorblad/wishdeck/commit/1c9d405f2750ef6ac2eb74f00be51c206e1cd73e))
* **navigation:** close mobile drawer after navigation ([29da232](https://github.com/jorblad/wishdeck/commit/29da2327a89548710da4c75ed2db9f6aea144f6f))


### 🐛 Bug Fixes

* **deps:** update dependency pinia to v4.1.0 ([d89ffdb](https://github.com/jorblad/wishdeck/commit/d89ffdb6a27735bfe3b3107611f295485eb937b6))
* **deps:** update dependency pinia to v4.1.0 ([269c314](https://github.com/jorblad/wishdeck/commit/269c314e40851d3516ceef4543ac733066855860))
* **deps:** update dependency quasar to v2.35.2 ([7505b3f](https://github.com/jorblad/wishdeck/commit/7505b3fe2b8bd4291f0d392a048384358ffb3c8f))
* **deps:** update dependency quasar to v2.35.2 ([8a1aaa7](https://github.com/jorblad/wishdeck/commit/8a1aaa70423a1674f7fc7a121bfe9a13e5d9fdda))
* **deps:** update dependency vue to v3.5.44 ([0fd49c2](https://github.com/jorblad/wishdeck/commit/0fd49c29778e802bef46dc4b593845c43d2ab43d))
* **deps:** update dependency vue to v3.5.44 ([f2c8a01](https://github.com/jorblad/wishdeck/commit/f2c8a01d8c4681378056da084740cd99cdce48b3))
* **deps:** update dependency vue-i18n to v11.4.15 ([dc4ff97](https://github.com/jorblad/wishdeck/commit/dc4ff975e0881213e93b5eef65f74b3728967aea))
* **deps:** update dependency vue-i18n to v11.4.15 ([ce5b49d](https://github.com/jorblad/wishdeck/commit/ce5b49d5da73f7aa7832a2523890c6921aa21817))
* **deps:** update dependency vue-i18n to v11.4.16 ([7dcc790](https://github.com/jorblad/wishdeck/commit/7dcc790540613ff67217e659f8d72024e11d5695))
* **deps:** update dependency vue-i18n to v11.4.16 ([cba951e](https://github.com/jorblad/wishdeck/commit/cba951ed55cfa701576bfb33df078757a21593aa))
* **deps:** update frontend ([a9ac785](https://github.com/jorblad/wishdeck/commit/a9ac7859007f4a243159e7c38b32bcb705c60632))
* **deps:** update frontend ([942d266](https://github.com/jorblad/wishdeck/commit/942d2669f2a6e88e5d87f759c21a5946b8cb8be1))
* **i18n:** translate remaining frontend labels ([8b85700](https://github.com/jorblad/wishdeck/commit/8b857004a7c4ca2f4ab380eacc886b5a46730096))
* **i18n:** translate remaining frontend labels ([1640cd3](https://github.com/jorblad/wishdeck/commit/1640cd31341ad2641462578be21b9866378f613c))
