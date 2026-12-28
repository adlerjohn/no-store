class NoStore < Formula
  desc "Remove new Finder .DS_Store files using macOS file system events"
  homepage "https://github.com/adlerjohn/no_store"
  # Reuse the authenticated tap clone for private installations.
  source = "file://#{File.expand_path("..", __dir__)}"
  url source, using: :git, revision: "28bb9b9c4cd5755ca9fd39979718fd08ffebaba5620e50ac5198d8df189df94c"
  version "0.1.0"
  license "Apache-2.0"
  head source, using: :git, branch: "main"

  depends_on :macos

  def install
    system "make", "build"
    (libexec/"bin").install ".build/no_store"
    (libexec/"Tools").install "Tools/exclusions.py"
    libexec.install "no_store"
    (bin/"no_store").write_env_script libexec/"no_store", NO_STORE_BREW: HOMEBREW_PREFIX/"bin/brew"
  end

  def caveats
    <<~EOS
      If switching from a source installation, run make uninstall in the source checkout first.
      Run brew services stop no_store before brew uninstall no_store.
      Your directory exclusions are preserved.
    EOS
  end

  service do
    name macos: "com.github.adlerjohn.no-store"
    run [opt_bin/"no_store", "run-service"]
    process_type :background
    keep_alive successful_exit: false
    throttle_interval 30
  end

  test do
    # Exercise the packaged CLI without accessing a real user's launch agent.
    assert_match "No user exclusions.", shell_output("#{bin}/no_store exclusions")
    assert_match "Usage:", shell_output("#{bin}/no_store help 2>&1", 2)
    assert_match "Usage:", shell_output("#{libexec}/bin/no_store 2>&1", 1)
  end
end
