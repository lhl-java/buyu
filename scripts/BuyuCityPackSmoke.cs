// Stage in Assets/Scripts only on the disposable QA project, after building the player.
#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using Buyu;
using BuyuClient.Art;
using BuyuClient.Fishing;
using BuyuClient.Theme;
using BuyuClient.UI;
using BuyuClient.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public sealed class BuyuCityPackSmoke : MonoBehaviour
{
    private float deadline;
    private bool failed;
    private Camera cam;
    private const string Harbor = "assets/scenes/scene-harbor/scene-harbor.png";
    private const string Shallow = "assets/scenes/scene-shallow/scene-shallow.png";
    private const string Coral = "assets/scenes/scene-coral/scene-coral.png";
    private const string Deep = "assets/scenes/scene-deep/scene-deep.png";
    private const string Palace = "assets/scenes/scene-palace/scene-palace.png";

    public static void Run()
    {
        EditorSceneManager.OpenScene("Assets/Scenes/BuyuOnlineMain.unity");
        new GameObject("CityPackSmoke").AddComponent<BuyuCityPackSmoke>();
        EditorApplication.isPlaying = true;
    }

    private void Update()
    {
        if (failed || (deadline > 0 && Time.realtimeSinceStartup > deadline))
        {
            Debug.LogError(failed ? "[CityQA] Runtime error" : "[CityQA] Timeout");
            EditorApplication.Exit(1);
        }
    }

    private static BuyuRegisteredControl Button(string family)
    {
        foreach (var text in FindObjectsByType<Text>())
        {
            if (text.name != "Message") continue;
            foreach (var control in text.transform.parent.GetComponentsInChildren<BuyuRegisteredControl>())
                if (control.FamilyId == family) return control;
        }
        return null;
    }

    private static void Check(bool ok, string name)
    {
        if (!ok) throw new InvalidOperationException("[CityQA] Failed " + name);
        Debug.Log("[CityQA] PASS " + name);
    }

    private static void CheckStock(BuyuArtCatalog art, int sea)
    {
        var roster = CityPackageGate.Settings.SpeciesFor(sea);
        foreach (int index in roster)
        {
            var actor = art.ResolveFishActorId((uint)index, null);
            foreach (var clip in art.Database.clips)
                if (clip.actorId == actor && !Array.TrueForAll(clip.frames, f => BuyuArtLoader.Available(f.file)))
                    throw new InvalidOperationException("[CityQA] missing clip " + clip.id);
        }
        Check(roster.Length > 0, $"sea {sea} all clips for {roster.Length} species");
    }

    private void Capture(string name, int w, int h)
    {
        var rt = new RenderTexture(w, h, 24);
        var prev = RenderTexture.active;
        cam.targetTexture = rt;
        Canvas.ForceUpdateCanvases();
        cam.Render();
        RenderTexture.active = rt;
        var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
        tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
        tex.Apply();
        File.WriteAllBytes(Path.Combine(Application.dataPath, "../../" + name + ".png"), tex.EncodeToPNG());
        RenderTexture.active = prev;
        cam.targetTexture = null;
        rt.Release();
        Destroy(rt);
        Destroy(tex);
    }

    private IEnumerator Start()
    {
        deadline = Time.realtimeSinceStartup + 240;
        Application.logMessageReceived += (msg, stack, kind) =>
        {
            // 7000.0.0b2 batch-mode editor search indexing can fail independently
            // of PlayMode. Preserve its full trace and report it separately.
            if (kind == LogType.Exception && msg.StartsWith("ArgumentOutOfRangeException", StringComparison.Ordinal)
                && stack.Contains("UnityEditor.Search.SearchInit.IndexationOnStartup") && !stack.Contains("Buyu"))
            {
                Debug.LogWarning("[CityQA] Editor search index failed. See Unity log.");
                return;
            }
            if (kind == LogType.Exception || kind == LogType.Error) failed = true;
        };
        // Guard the wire shapes JsonUtility alone cannot support.
        var wire = BuyuMetaApiClient.WireOptions;
        var request = new { player_id = ulong.MaxValue, display_name = "青澜", expected_price = 9007199254740993L };
        var encoded = JsonSerializer.SerializeToUtf8Bytes(request, request.GetType(), wire);
        var payload = JsonNode.Parse(encoded);
        Check(payload["player_id"].GetValue<ulong>() == ulong.MaxValue
              && payload["display_name"].GetValue<string>() == "青澜"
              && payload["expected_price"].GetValue<long>() == request.expected_price, "exact request IDs and price");
        var parsed = JsonSerializer.Deserialize<PlayerProfileDto>(
            @"{""player_id"":""18446744073709551615"",""encyclopedia"":{""3"":{""caught_count"":5}},
              ""travel_pass_book_free_claimed"":{""spring"":[2,6]},""unused"":true}", wire);
        Check(parsed.player_id == ulong.MaxValue && parsed.encyclopedia[3].caught_count == 5
              && parsed.travel_pass_book_free_claimed["spring"][1] == 6, "profile dictionaries and quoted IDs");
        Check(JsonNode.DeepEquals(payload, JsonNode.Parse(BuyuWebJson.Encode(request))), "WebGL request exact numbers");
        var profile = BuyuWebJson.Decode<PlayerProfileDto>(JsonSerializer.SerializeToUtf8Bytes(parsed, wire));
        Check(profile.player_id == ulong.MaxValue && profile.encyclopedia[3].caught_count == 5
              && profile.travel_pass_book_free_claimed["spring"][1] == 6, "WebGL nested profile maps");
        var coded = BuyuWebJson.Decode<PveWorkshopTemplateDto>(
            System.Text.Encoding.UTF8.GetBytes(@"{""CREATOR_ID"":""18446744073709551615"",""tide_pace_mult"":""1.25"",""other"":true}"));
        Check(coded.creator_id == ulong.MaxValue && coded.tide_pace_mult == 1.25f
              && coded.sea_zone == 2 && coded.enable_free_llm_advisor, "WebGL quoted numbers and absent defaults");
        using (var evt = new TableEventJson(@"{""options"":[{""id"":""lucky""}],""count"":3,""empty"":null}"))
        {
            var options = BuyuWebJson.Decode<System.Collections.Generic.List<RoguePerkDto>>(evt["options"].Value);
            Check(evt["count"]?.GetInt32() == 3 && options[0].id == "lucky" && evt["missing"] == null && evt["empty"] == null,
                  "WebGL event fields and choices");
        }
        var ctrl = FindAnyObjectByType<BuyuOnlineGameController>();
        while (!ctrl.IsVisualAuditReady) yield return null;
        Check(BuyuArtLoader.Available(Harbor) && !BuyuArtLoader.Available(Shallow)
              && !BuyuArtLoader.Available(Coral) && !BuyuArtLoader.Available(Deep)
              && !BuyuArtLoader.Available(Palace), "main only");
        ctrl.VisualAuditShowLobby();
        cam = Camera.main;
        var canvas = Array.Find(FindObjectsByType<Canvas>(), c => c.isRootCanvas);
        canvas.renderMode = RenderMode.ScreenSpaceCamera;
        canvas.worldCamera = cam;
        canvas.planeDistance = 10;
        var manager = BuyuThemeManager.Instance;
        var theme = manager.ActiveTheme;
        var oldOrientation = manager.ActiveOrientation;
        var art = new BuyuArtCatalog();
        var gate = new CityPackageGate(canvas.transform, art, (_, _) => { });
        yield return gate.Ensure(theme, CityPackageGate.Harbor, null);
        var panels = (BuyuMetaPanelsController)typeof(BuyuOnlineGameController)
            .GetField("_panels", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)
            .GetValue(ctrl);
        var liveGate = (ICityPackageGate)typeof(BuyuOnlineGameController)
            .GetField("_cityGate", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)
            .GetValue(ctrl);
        Check(GameObject.Find("FishingTable") == null &&
              Array.TrueForAll(art.Database.cannons, c => !BuyuArtLoader.Available("assets/" + c.barrelAssetId + ".png")) &&
              !BuyuArtLoader.Available("assets/ui/ui-fidelity-v4/signin-fishing-hero.png") &&
              !BuyuArtLoader.Available("assets/ui/ui-fidelity-v4/ranking-champion-podium.png") &&
              !BuyuArtLoader.Available("assets/ui/multiplayer-v1/ice-frost-screen.png") &&
              !BuyuArtLoader.Available("assets/illustrations/event-banner.png") &&
              !BuyuArtLoader.Available("assets/ornaments/stage-marker.png") &&
              !BuyuArtLoader.Available("assets/ui/hud/slot-normal.png") &&
              BuyuArtLoader.Available("assets/ui/additions/slider-thumb-normal.png") &&
              !BuyuArtLoader.Available("assets/ui/hud/toggle-on.png") &&
              Array.TrueForAll(art.Database.clips, c => c.action != "swim" || !BuyuArtLoader.Available(c.frames[0].file)),
              "no table, event or fish preview on boot");
        IEnumerator OpenFeature(string key, Action open, bool cancel = false)
        {
            open();
            while (Button("primary") == null && liveGate.Busy) yield return null;
            Check(!liveGate.HasFeature(key) && Button("primary") != null, "first prompt " + key);
            Button(cancel ? "secondary" : "primary").OnSubmit(new BaseEventData(EventSystem.current));
            while (liveGate.Busy) yield return null;
            yield return null;
            Check(liveGate.HasFeature(key) != cancel && !failed, (cancel ? "cancel " : "mount ") + key);
            if (cancel) yield break;
            ctrl.VisualAuditCloseModals();
            yield return null;
            open();
            Check(!liveGate.Busy && Button("primary") == null, "reopen without download " + key);
            yield return null;
        }
        yield return OpenFeature("codex", ctrl.VisualAuditOpenEncyclopediaModal, true);
        Check(!BuyuArtLoader.Available(art.FishSwimClips[0].frames[0].file), "cancel kept lobby");
        yield return OpenFeature("codex", ctrl.VisualAuditOpenEncyclopediaModal);
        Check(GameObject.Find("FishBig") != null, "codex visible after download");
        Check(art.FishSwimClips.Count == 36 && Array.TrueForAll(art.Database.clips,
            c => c.action != "swim" || (BuyuArtLoader.Available(c.frames[0].file)
                && !BuyuArtLoader.Available(c.frames[1].file))), "codex previews only");
        ctrl.VisualAuditCloseModals();
        yield return null;
        manager.SetOrientation(UiOrientation.Landscape);
        yield return null;
        Capture("lobby-landscape", 1920, 1080);
        string portraitRoot = "assets/themes/" + manager.ActiveThemeKey + "/ui/portrait/";
        bool PortraitReady() => BuyuArtLoader.Available(portraitRoot + "modal-shell.png") &&
                                BuyuArtLoader.Available(portraitRoot + "bottom-dock.png") &&
                                BuyuArtLoader.Available(portraitRoot + "top-header.png");
        if (oldOrientation == UiOrientation.Landscape)
        {
            Check(!PortraitReady(), "landscape skips portrait UI");
            panels.RequestOrientation(UiOrientation.Portrait, () => manager.SetOrientation(UiOrientation.Portrait));
            while (liveGate.Busy && Button("secondary") == null) yield return null;
            Check(liveGate.Busy && Button("secondary") != null, "portrait consent before change");
            Button("secondary").OnSubmit(new BaseEventData(EventSystem.current));
            while (liveGate.Busy) yield return null;
            yield return null;
            Check(manager.ActiveOrientation == UiOrientation.Landscape && !PortraitReady(), "cancel keeps landscape");
            panels.RequestOrientation(UiOrientation.Portrait, () => manager.SetOrientation(UiOrientation.Portrait));
            while (liveGate.Busy && Button("primary") == null) yield return null;
            Check(liveGate.Busy && Button("primary") != null, "portrait prompt on retry");
            Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
            while (liveGate.Busy) yield return null;
        }
        else manager.SetOrientation(UiOrientation.Portrait);
        yield return null;
        Check(PortraitReady() && manager.ActiveOrientation == UiOrientation.Portrait, "verified portrait UI mounted");
        Capture("lobby-portrait", 1080, 1920);
        manager.SetOrientation(UiOrientation.Landscape);
        panels.RequestOrientation(UiOrientation.Portrait, () => manager.SetOrientation(UiOrientation.Portrait));
        while (liveGate.Busy && Button("primary") == null) yield return null;
        Check(!liveGate.Busy && manager.ActiveOrientation == UiOrientation.Portrait, "cached portrait switch");
        manager.SetOrientation(UiOrientation.Landscape);
        yield return OpenFeature("events", () => panels.OpenEventsPanel());
        Check(BuyuArtLoader.Available("assets/ornaments/stage-marker.png"), "event progress marker");
        ctrl.VisualAuditCloseModals();
        yield return null;
        bool HasPortrait(uint id) => BuyuArtLoader.Available(art.GetAsset(art.GetPortraitId(id)).file);
        Check(HasPortrait(0) && !HasPortrait(1) && !HasPortrait(14), "only default portrait in harbor");
        yield return liveGate.EnsurePortrait(art.GetAsset(art.GetPortraitId(14)).file);
        Check(HasPortrait(14) && !HasPortrait(1) && !liveGate.HasFeature("friends") && Button("primary") == null,
              "saved avatar mounts one block without a roster prompt");
        yield return OpenFeature("friends", () => panels.OpenFriendsPanel());
        for (uint id = 0; id < art.TotalPortraitCount; id++) Check(HasPortrait(id), "portrait " + id);
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("profile", () => panels.OpenProfilePanel());
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("cannons", () => panels.OpenCannonsPanel());
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("shop", ctrl.VisualAuditOpenShopModal);
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return null;
        yield return OpenFeature("rooms", ctrl.VisualAuditOpenRoomsModal);
        Check(Array.TrueForAll(art.Database.cannons, c => BuyuArtLoader.Available("assets/" + c.barrelAssetId + ".png")
              && !BuyuArtLoader.Available("assets/" + c.baseAssetId + ".png")), "room previews without bases");
        ctrl.VisualAuditCloseModals();
        yield return null;
        ctrl.VisualAuditOpenSignInModal();
        while (liveGate.Busy && Button("primary") == null) yield return null;
        Check(liveGate.HasFeature("signin") && Button("primary") == null, "reuse welcome art from friends");
        Check(BuyuArtLoader.Available("assets/ui/ui-fidelity-v4/signin-fishing-hero.png"), "welcome art");
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("bag", ctrl.VisualAuditOpenBagModal);
        Check(BuyuArtLoader.Available("assets/ui/hud/slot-normal.png"), "bag slots");
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("settings", ctrl.VisualAuditOpenSettingsModal);
        Check(BuyuArtLoader.Available("assets/ui/hud/toggle-on.png"), "settings toggles");
        ctrl.VisualAuditCloseModals();
        yield return null;
        yield return OpenFeature("ranking", ctrl.VisualAuditOpenRankingModal);
        Check(BuyuArtLoader.Available("assets/ui/ui-fidelity-v4/ranking-champion-podium.png"), "podium art");
        ctrl.VisualAuditCloseModals();
        bool entered = false;
        for (int attempt = 0; attempt < 3; attempt++)
        {
            StartCoroutine(gate.Ensure(theme, 2, () => entered = true));
            while (Button("primary") == null && gate.Busy) yield return null;
            Check(!entered && Button("primary") != null, "gated " + attempt);
            if (attempt == 0) Capture("coral-confirm", 1920, 1080);
            Button(attempt == 0 ? "secondary" : "primary").OnSubmit(new BaseEventData(EventSystem.current));
            yield return null;
            if (attempt == 1)
            {
                while (Button("secondary") == null && gate.Busy) yield return null;
                Button("secondary").OnSubmit(new BaseEventData(EventSystem.current));
            }
            while (gate.Busy) yield return null;
            yield return null;
            Check(entered == (attempt == 2), "cancel, abort or enter " + attempt);
        }
        Check(BuyuArtLoader.Available(Coral) && art.LoadSprite("scenes/scene-coral") != null
              && !BuyuArtLoader.Available(Shallow), "coral without shallow");
        CheckStock(art, 2);
        entered = false;
        yield return gate.Ensure(theme, 2, () => entered = true);
        Check(entered && Button("primary") == null, "second entry without dialog");
        // A new gate must be able to reconstruct its index from the disk cache.
        var warm = new CityPackageGate(canvas.transform, art, (_, _) => { });
        entered = false;
        yield return warm.Ensure(theme, 2, () => entered = true);
        Check(entered && Button("primary") == null, "disk cache on reopen");
        if (CityPackageGate.Settings.allow_runtime_theme_switch)
        {
            Check(manager.DefaultPriorityTheme == theme, "default priority theme matches config");
            ctrl.VisualAuditOpenThemePackageSelectorModal();
            yield return null;
            Check(Array.Exists(FindObjectsByType<Text>(), t => t.text != null && t.text.Contains("【出包默认优先包】")),
                "theme selector displays configured default priority badge");
            var pullBtn = GameObject.Find("Btn_primary_拉取并切换")?.GetComponent<BuyuRegisteredControl>();
            Check(pullBtn != null, "uncached remote theme offers pull-and-switch action");
            pullBtn.OnSubmit(new BaseEventData(EventSystem.current));
            while (Button("primary") == null && liveGate.Busy) yield return null;
            if (liveGate.Busy) Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
            while (liveGate.Busy) yield return null;
            yield return null;
            Check(manager.ActiveTheme != theme && liveGate.IsThemeReadyLocally(manager.ActiveTheme, CityPackageGate.Harbor),
                "pulled remote theme package and switched");
            var instantBackBtn = GameObject.Find("Btn_primary_立即切换")?.GetComponent<BuyuRegisteredControl>();
            Check(instantBackBtn != null, "cached default priority theme offers zero-wait instant switch");
            instantBackBtn.OnSubmit(new BaseEventData(EventSystem.current));
            while (liveGate.Busy) yield return null;
            yield return null;
            Check(manager.ActiveTheme == theme, "instant switch back to cached priority theme");
            PlayerPrefs.DeleteKey("buyu_selected_theme_" + manager.DefaultPriorityThemeKey);
            ctrl.VisualAuditCloseModals();
            yield return null;

            ThemeId next = theme == ThemeId.Native ? ThemeId.CocCartoon : ThemeId.Native;
            StartCoroutine(gate.Ensure(next, 2, () => manager.SetTheme(next)));
            while (Button("primary") == null && gate.Busy) yield return null;
            if (gate.Busy) Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
            while (gate.Busy) yield return null;
            Check(manager.ActiveTheme == next && !BuyuArtLoader.Available(Deep)
                  && !BuyuArtLoader.Available(Palace), "theme swap limited to current sea");
            manager.SetTheme(theme);
        }
        // Corrupt a block only in the disposable QA copy. The gate must not
        // enter, cache the rejected bytes or advance before an explicit retry.
        var qa = Path.GetFullPath(Path.Combine(Application.dataPath, "../BuyuArt"));
        var manifest = JsonNode.Parse(File.ReadAllText(Path.Combine(qa, "pack_" + manager.ActiveThemeKey + "_city_deep.json")));
        string sha = null;
        foreach (var item in manifest["blocks"].AsArray())
        {
            string hash = (string)item["sha256"];
            if (File.Exists(Path.Combine(Application.dataPath, "../Library/BuyuArt-v1", hash))) continue;
            sha = hash;
            break;
        }
        Check(sha != null, "uncached deep block");
        var block = Path.Combine(qa, "blocks", sha + ".bin");
        byte[] original = File.ReadAllBytes(block);
        entered = false;
        try
        {
            File.WriteAllBytes(block, new byte[] { 0, 1, 2 });
            StartCoroutine(gate.Ensure(theme, 3, () => entered = true));
            while (Button("primary") == null && gate.Busy) yield return null;
            Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
            yield return null;
            while (gate.Busy && !Array.Exists(FindObjectsByType<Text>(), t => t.text == "资源校验失败"))
                yield return null;
            Check(!entered && gate.Busy && !BuyuArtLoader.Available(Deep), "corrupt block rejected");
        }
        finally { File.WriteAllBytes(block, original); }
        Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
        yield return null;
        while (Button("primary") == null && gate.Busy) yield return null;
        if (gate.Busy) Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
        while (gate.Busy) yield return null;
        Check(entered && BuyuArtLoader.Available(Deep) && !BuyuArtLoader.Available(Palace), "retry after repair");
        CheckStock(art, 3);
        foreach (int sea in new[] { 1, 4 })
        {
            string scene = sea == 1 ? Shallow : Palace;
            entered = false;
            StartCoroutine(gate.Ensure(theme, sea, () => entered = true));
            while (Button("primary") == null && gate.Busy) yield return null;
            Check(gate.Busy && !entered && !BuyuArtLoader.Available(scene), "consent before sea " + sea);
            Button("primary").OnSubmit(new BaseEventData(EventSystem.current));
            while (gate.Busy) yield return null;
            yield return null;
            Check(entered && BuyuArtLoader.Available(scene), "entered sea " + sea);
            CheckStock(art, sea);
            entered = false;
            yield return gate.Ensure(theme, sea, () => entered = true);
            Check(entered && Button("primary") == null, "reopen sea " + sea);
        }
        manager.SetOrientation(oldOrientation);
        bool done = BuyuInteractiveTutorialOverlay.IsAlreadyCompleted(false);
        string action = null;
        var tutorial = BuyuInteractiveTutorialOverlay.AttachIfNeeded((RectTransform)canvas.transform, art,
            false, true, (a, _) => action = a);
        tutorial.NotifyPlayerFiredOrCaught();
        tutorial.NotifyPlayerCastSkillOrGuard();
        tutorial.NotifyPlayerPickedPerkOrAdjustedBet();
        tutorial.NotifyPlayerTriggeredUltimateOrSword();
        Check(action == "complete" && BuyuInteractiveTutorialOverlay.IsAlreadyCompleted(false), "tutorial completion");
        yield return null;
        tutorial = BuyuInteractiveTutorialOverlay.AttachIfNeeded((RectTransform)canvas.transform, art,
            false, true, (a, _) => action = a);
        tutorial.SkipImmediately();
        Check(action == "skip", "tutorial replay and skip");
        yield return null;
        ctrl.VisualAuditShowTutorialAndResonanceTable(false);
        yield return null;
        Check(FindObjectsByType<BuyuInteractiveTutorialOverlay>().Length == 1
              && GameObject.Find("First60sOnboardRibbon") == null, "only the interactive tutorial is visible");
        ctrl.VisualAuditShowLobby();
        yield return null;
        ctrl.VisualAuditOpenSettlementModal();
        yield return null;
        Check(GameObject.Find("Btn_secondary_复制战报") != null &&
              !Array.Exists(FindObjectsByType<BuyuRegisteredControl>(), b => b.name.Contains("复制挑衅码")),
              "normal report has no invented duel code");
        ctrl.VisualAuditCloseModals();
        yield return null;
        foreach (bool win in new[] { true, false })
        {
            long paid = win ? 2600 : 1800;
            long score = win ? 8700 : 1200;
            var blitz = new BuyuClient.Net.BlitzSettleResultDto
            {
                final_score = score, target_score = 1200, beat_challenger = win, challenger_name = "出题人",
                leisure_reward_coins = paid, duel_code = "PK6ABC",
            };
            panels.OpenSettlementPanel(new BuyuClient.Proto.Fishing.FishingLeaveTableResponse { CoinsWon = 9988 },
                null, blitz);
            yield return null;
            bool Contains(string text) => Array.Exists(FindObjectsByType<Text>(), t => t.text == text);
            Check(Contains($"休闲灵币 ×{paid:N0}") && !Contains($"灵币 ×{9988:N0}") &&
                  Contains($"{score:N0} 分") && Contains($"{1200:N0} 分") &&
                  Contains(win ? "挑战目标 · 已超越" : "挑战目标 · 平分") &&
                  GameObject.Find("Btn_secondary_复制挑衅码 PK6ABC") != null,
                  win ? "duel victory displays wallet credit" : "tied duel displays wallet credit");
            ctrl.VisualAuditCloseModals();
            yield return null;
        }
        BuyuInteractiveTutorialOverlay.MarkLocalAndCloudState(done);
        Debug.Log("[CityQA] finished errors=" + failed);
        EditorApplication.Exit(failed ? 1 : 0);
    }
}
#endif
