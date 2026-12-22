# Google Play Store and GMS

- Play Store and Google Mobile Services are proprietary Google software. They are not part of AOSP.
- Legal distribution on a device requires a Google GMS licence (MADA) and passing the Compatibility Test Suite and other required test suites for the Compatibility Definition Document (https://source.android.com/docs/compatibility/cdd). Android TV has its own additional requirements.
- An individual project cannot realistically obtain this. NEXUS TV OS therefore **ships without Google apps**.
- The project will not redistribute Google APKs and will not bypass Play Integrity, SafetyNet or attestation.
- The OS keeps standard AOSP behaviour so that apps from other sources (APK installs, user-chosen stores) work, and so that a licensed partner could add GMS.
- Installing Play Store by hand on an uncertified build may fail Play Integrity, and many apps (streaming, banking) may refuse to run. We will document this honestly. We will not hide it.
