#!/usr/bin/env python3
"""Verify both message effects, their shared mask, and live and cold transitions."""
import argparse
import os
from pathlib import Path
import re
import tempfile
import uuid

from album_editor import verify_stage_outputs
from swift_member_code import code_view
from full_244_parity_runtime import preferences_fixture
from validate_local_copy_delivery import run
from validate_quick_format import block


def validate(source, swiftc):
    prior = verify_stage_outputs(source, 'message-translucency')
    plan = verify_stage_outputs(source, 'glass-messages')
    geometry = verify_stage_outputs(source, 'message-bubble-geometry')
    reaction_footer = verify_stage_outputs(source, 'message-reaction-footer-height')
    verify_stage_outputs(source, 'message-glass-rim')
    panel = verify_stage_outputs(source, 'message-panel-glass')
    resize = verify_stage_outputs(source, 'message-glass-resize')
    assert resize['inputs'] == {path: panel['outputs'][path] for path in resize['outputs']}
    long_send = verify_stage_outputs(source, 'message-glass-long-send')
    assert all(long_send['inputs'][path] == digest for path, digest in resize['outputs'].items())
    first_display = verify_stage_outputs(source, 'message-glass-first-display')
    assert first_display['inputs'] == {path: long_send['outputs'][path] for path in resize['outputs']}
    live_layout = verify_stage_outputs(source, 'message-glass-live-layout')
    assert live_layout['inputs'] == first_display['outputs']
    surface_resize = verify_stage_outputs(source, 'message-glass-surface-resize')
    assert surface_resize['inputs'] == live_layout['outputs']
    final_layout = verify_stage_outputs(source, 'message-glass-final-layout')
    assert final_layout['inputs'] == surface_resize['outputs']
    tails = verify_stage_outputs(source, 'message-glass-tails')
    assert tails['inputs'] == final_layout['outputs']
    motion = verify_stage_outputs(source, 'message-glass-transcription')
    transcript = verify_stage_outputs(source, 'transcription-motion')
    glass_mask = verify_stage_outputs(source, 'message-glass-mask')
    coverage = verify_stage_outputs(source, 'message-glass-coverage')
    sequence = verify_stage_outputs(source, 'message-glass-sequence')
    shared = verify_stage_outputs(source, 'message-glass-shared-mask')
    for stage, path in [(motion, 'submodules/Display/Source/ContainedViewLayoutTransition.swift'),
                        (long_send, 'submodules/TelegramUI/Sources/ChatMessageTransitionNode.swift')]:
        assert shared['inputs'][path] == stage['outputs'][path]
        assert shared['outputs'][path] == stage['inputs'][path], 'Restore the stock animator and send routing'
    background_path = 'submodules/ChatMessageBackground/Sources/ChatMessageBackground.swift'
    assert sequence['inputs'] == {background_path: coverage['outputs'][background_path]}
    assert coverage['outputs'].keys() == resize['outputs'].keys() | {
        'submodules/TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift'
    }
    assert glass_mask['base_tree'] == transcript['native_tree']
    assert all(glass_mask['inputs'][path] == motion['outputs'][path] for path in tails['outputs'])
    assert all(glass_mask['inputs'][path] == transcript['outputs'][path] for path in glass_mask['inputs'].keys() - tails['outputs'].keys())
    assert all(motion['inputs'][path] == digest for path, digest in tails['outputs'].items())
    assert plan['inputs'] == {path: prior['outputs'][path] for path in plan['outputs']}
    background_module = source / 'submodules/ChatMessageBackground'
    background = (background_module / 'Sources/ChatMessageBackground.swift').read_text()
    assert 'import NagramiXCore' in background.splitlines()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (background_module / 'BUILD').read_text()
    ui = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    for setting, title in [('translucentMessages', 'MessageTranslucency'), ('glassMessages', 'GlassMessages')]:
        updater = 'update' + setting[0].upper() + setting[1:]
        switch_row = ui.split(f'case let .{setting}(value):', 1)[1].split('\n        case ', 1)[0]
        assert 'ItemListSwitchItem(' in switch_row and f'updated: arguments.{updater}' in switch_row
        assert f'title: presentationData.strings.nagramiXLocalized("NagramiX.Settings.Chats.{title}")' in switch_row
        assert f'.{setting}(settings.{setting})' in ui
        assert f'{updater}: {{ value in update {{ $0.{setting} = value }} }}' in ui
    assert 'case .translucentMessages: return 1006\n            case .glassMessages: return 1007' in ui
    catalog = source / 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings'
    assert '"NagramiX.Settings.Chats.MessageTranslucency" = "Полупрозрачные сообщения";' in catalog.read_text()
    assert '"NagramiX.Settings.Chats.GlassMessages" = "Стеклянные сообщения";' in catalog.read_text()

    chat = source / 'submodules/TelegramUI/Components/Chat'
    bubble = (chat / 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift').read_text()
    update = bubble.index('strongSelf.backgroundNode.updateNagramiXAppearance(')
    style_inputs = bubble[update:bubble.index('strongSelf.backgroundNode.setType(', update)]
    assert 'bubbleCorners: item.presentationData.chatBubbleCorners' in style_inputs
    assert 'allowsGlass: !usesCircularMask' in style_inputs
    assert 'strongSelf.backgroundWallpaperNode.setType(type: backgroundType' in bubble[update:]
    extraction = block(bubble, 'self.mainContextSourceNode.isExtractedToContextPreviewUpdated =')
    assert 'self.backgroundWallpaperNode.setMaskMode(self.backgroundMaskMode)' in extraction
    assert 'let disablesComments = !hasInstantVideo' in bubble and 'let usesCircularMask = !disablesComments' in bubble
    assert bubble.index('?.releaseBubbleMasks()') < update
    assert bubble.count('video.updateBubbleMasks()') == 2
    assert '|| self.backgroundNode.nagramiXFillOpacity < 1.0' in bubble
    assert 'animation.animator.updateFrame(layer: strongSelf.backgroundWallpaperNode.layer' not in bubble
    assert bubble.count('strongSelf.backgroundWallpaperNode.updateFrame(backgroundFrame, animator: animation.animator)') == 1
    send_transition = (source / 'submodules/TelegramUI/Sources/ChatMessageTransitionNode.swift').read_text()
    send_entry = block(send_transition, 'private func beginAnimation(itemNode:')
    assert 'nagramiXShouldKeepSendInHistory' not in bubble + send_entry
    assert 'contextSourceNode = itemNode.mainContextSourceNode' in send_entry
    assert re.search(r'beginAnimation\(itemNode: itemNode, source: currentSource\)\s+initiated\(\)', send_transition)
    assert 'max(contentSize.width, headerSize.width) + layoutConstants.bubble.contentInsets.left + layoutConstants.bubble.contentInsets.right' in bubble
    text_node = (chat / 'ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift').read_text()
    text_footer_measurement = block(text_node[text_node.index('boundingSize = textFrameWithoutInsets.size'):],
                                    'if let statusSizeAndApply = statusSizeAndApply, !hasDraft {')
    bubble_width = block(bubble[bubble.index('let (intrinsicSize, apply) = finalize(finalizeWidth)'):],
                         'if bubbleStyle == .bubble && !properties.isDetached {')
    assert 'let statusFrame = CGRect(origin: CGPoint(x: textFrameWithoutInsets.minX,' in text_node
    assert 'size: statusSizeAndApply.0)' in text_node
    status_node = (chat / 'ChatMessageDateAndStatusNode/Sources/ChatMessageDateAndStatusNode.swift').read_text()
    assert 'let offset: CGFloat = -UIScreenPixel' in status_node
    assert 'backgroundInsets.top + 1.0 + offset + verticalInset), size: date.size)' in status_node
    footer_types = '\n'.join((
        block(status_node, 'private struct DateAndStatusVerticalLayout {'),
        *(line for line in status_node.splitlines() if line.startswith(('let reactionButtonLeadingBleed:', 'let reactionButtonSpacing:'))),
        block(status_node, 'func packReactionRows('),
    ))
    footer_layout = block(status_node, 'verticalLayoutForWidth = { width in').replace('arguments.constrainedSize.width', 'width')
    item_view = (chat / 'ChatMessageItemView/Sources/ChatMessageItemView.swift').read_text()
    wide_post = block(item_view, 'public func updateNagramiXWidePostContainer(')
    assert wide_post.index('background.updateNagramiXAppearance(') < wide_post.index('background.setType(')
    assert 'background.backdropNode = backdrop' in wide_post
    assert 'backdrop.setType(type: type' in wide_post
    assert 'maskMode = background.nagramiXFillOpacity < 1.0' in wide_post
    controller = (source / 'submodules/TelegramUI/Sources/ChatControllerNode.swift').read_text()
    observer = block(controller, 'for name in [NagramiXTabSettings.wideChannelPostsChangedNotification,')
    assert 'NagramiXTabSettings.translucentMessagesChangedNotification' in observer
    assert 'queue: .main' in observer

    fixture = (Path(__file__).with_name('tests') / 'NagramiXMessageTranslucency.swift').read_text()
    voice = (chat / 'ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift').read_text()
    video = (chat / 'ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift').read_text()
    circle = (chat / 'ChatMessageInstantVideoBubbleContentNode/Sources/ChatMessageInstantVideoBubbleContentNode.swift').read_text()
    fixture = fixture.replace('// CIRCLE_MASK_METHODS', '\n'.join(
        block(circle, 'public func ' + name + '()').replace('public ', '')
        for name in ('updateBubbleMasks', 'releaseBubbleMasks')))
    assert 'let currentExpanded = strongSelf.isExpanded' in circle and 'if reused || currentExpanded != isExpanded' in circle
    assert 'strongSelf.updateTranscript(' in voice and 'strongSelf.resetTranscript()' in voice
    assert 'strongSelf.textNode.view.snapshotContentTree()' not in voice
    assert 'self.textClippingNode.clipsToBounds = true' in voice
    voice_motion = voice[voice.index('    private var transcriptTarget:'):voice.index('    private var isWaitingForCollapse:')]
    video_motion = video[video.index('    public final class AnimateFileNodeDescription'):video.index('    public func targetForStoryTransition(')]
    for body in (voice_motion, video_motion):
        code = code_view(body)
        assert not any(token in code for token in ('snapshot', '.animateAlpha(', 'removeAllAnimations('))
    file_bridge = block(circle, 'extension ChatMessageInteractiveInstantVideoNode.AnimateFileNodeDescription {')
    state = circle[circle.index('let currentExpanded = strongSelf.isExpanded'):
                   circle.index('strongSelf.isExpanded = isExpanded') + len('strongSelf.isExpanded = isExpanded')]
    change = block(circle, 'if reused || currentExpanded != isExpanded {')
    clipping = block(bubble, 'if strongSelf.clippingNode.layer.bounds != backgroundFrame {')
    harness = (Path(__file__).with_name('tests') / 'NagramiXTranscriptMotion.swift').read_text()
    fixture += (harness.replace('// VOICE_MOTION', voice_motion)
                .replace('// VIDEO_MOTION', video_motion.replace('public ', ''))
                .replace('// VIDEO_BRIDGE', file_bridge)
                .replace('// VIDEO_STATE', state)
                .replace('// VIDEO_CHANGE', change)
                .replace('// CLIP_MOTION', clipping))
    model = preferences_fixture(source).split('func snapshot(', 1)[0].replace('UserDefaults.standard', 'translucencyDefaults')
    render_background = block(background, 'public func setType(type: ChatMessageBackgroundType, highlighted:')
    assert 'hasWallpaper && !self.nagramiXUsesTranslucentFill && !self.nagramiXUsesGlass' in render_background
    assert render_background.count('if maskMode && !highlighted && (self.nagramiXUsesTranslucentFill ||') == 2
    assert 'self.outlineImageNode.image = outlineImage' in render_background
    assert 'NagramiXBubbleSilhouette' not in background and 'NagramiXGlassShape' not in background
    assert 'outlineImage = nil' in render_background
    send = block(background.split('public final class ChatMessageShadowNode:', 1)[0], 'public func animateFrom(sourceView:')
    skip_snapshot = block(send, 'if self.backdropNode?.backgroundContent is NagramiXGlassBubbleBackgroundNode')
    assert 'return' in skip_snapshot and send.index(skip_snapshot) < send.index('self.view.addSubview(sourceView)')
    fixture = fixture.replace('// FOREGROUND_SEND', skip_snapshot)
    properties = (
        'public private(set) var nagramiXFillOpacity:', 'private var nagramiXUsesTranslucentFill',
        'private var nagramiXUsesGlass =',
    )
    background_properties = '\n'.join((
        block(background, 'public weak var backdropNode: ChatMessageBubbleBackdrop?'),
        *(next(line.strip() for line in background.splitlines() if line.strip().startswith(marker)) for marker in properties),
        block(background, 'public func updateNagramiXAppearance('),
    ))
    backdrop_properties = '\n'.join((
        block(background, 'public private(set) var backgroundContent: WallpaperBubbleBackgroundNode?'),
        *(next(line.strip() for line in background.splitlines() if line.strip().startswith(marker)) for marker in (
            'fileprivate var usesTranslucentFill', 'fileprivate var usesGlass =',
        )),
        block(background, 'fileprivate var fillOpacity: CGFloat'),
    ))
    backdrop = block(background, 'public final class ChatMessageBubbleBackdrop: ASDisplayNode')
    render_backdrop = block(backdrop, 'public func setType(')
    update_frames = '\n'.join((
        block(backdrop, 'public override init()'),
        block(backdrop, 'public override var frame:'),
        block(backdrop, 'public func setMaskMode('),
        block(backdrop, 'private func applyBackdropMask('),
        block(backdrop, 'func installGlass('),
        backdrop[backdrop.index('private func updateGlassFrames('):backdrop.index('public func animateFrom(')],
        block(backdrop, 'public func animateFrom('),
        block(backdrop, 'public func setTearBands('),
    )).replace('public ', '')
    assert backdrop.count('self.view.mask = self.maskView') == 1
    assert 'self.view.mask = nil' not in backdrop and 'self.clipsToBounds = false' not in backdrop
    assert 'self.clipsToBounds = true' in block(backdrop, 'public override init()')
    assert backdrop.count('self.maskView?.updateFrame(bounds.insetBy(dx: -maskInset, dy: -maskInset),') == 3
    assert 'self.applyBackdropMask()' in block(backdrop, 'func installGlass(')
    assert 'self.applyBackdropMask()' in block(backdrop, 'func updateContent(')
    assert 'glass' not in block(backdrop, 'public func animateFrom(').lower()
    assert 'self.updateContent(type: type, backgroundNode: backgroundNode, typeUpdated: typeUpdated)' in render_backdrop
    glass_node = '\n'.join(block(background, marker) for marker in (
        'public enum ChatMessageBackgroundMergeType:', 'public enum ChatMessageBackgroundType:',
        'final class NagramiXGlassBubbleBackgroundNode:',
    ))
    build = (background_module / 'BUILD').read_text().split('testonly', 1)[0]
    assert 'import GlassBackgroundComponent' in background.splitlines()
    assert '"//submodules/TelegramUI/Components/GlassBackgroundComponent:GlassBackgroundComponent"' in build
    components = source / 'submodules/TelegramUI/Components'
    tab_bar = (components / 'TabBarComponent/Sources/TabBarComponent.swift').read_text()
    material = (components / 'GlassBackgroundComponent/Sources/GlassBackgroundComponent.swift').read_text()
    assert 'LiquidLensView(kind: .externalContainer, backgroundTintColor: GlassBackgroundView.TintColor(kind: .untinted))' in tab_bar
    assert 'public func update(size: CGSize, cornerRadius: CGFloat, isDark: Bool, tintColor: TintColor, isInteractive: Bool = false, isVisible: Bool = true, transition: ComponentTransition)' in material
    assert 'UIGlassEffect(style: nativeTint.isClear ? .clear : .regular)' in material
    # Other Telegram panels must keep their native resize and renewal paths.
    native_update = block(material, 'func update(size: CGSize, shape: Shape, isDark: Bool,')
    assert 'nativeView.bounds.size != size' in native_update
    assert 'nativeView.frame = CGRect(origin: CGPoint(), size: size)' in native_update
    renew = block(material, 'public func renewNativeView()')
    assert 'let size = nativeParamsView.bounds.size' in renew
    assert 'nativeView.frame = CGRect(origin: CGPoint(), size: size)' in renew
    assert 'self.nativeView = nativeView' in renew
    # A UIVisualEffectView cannot safely sit below a masked ancestor. Only
    # bubbles opt into Telegram's layer-backed material. No global setting.
    masked_panel = block(material, 'public final class MaskedGlassBackgroundView:')
    setup = block(material, 'public override init(frame: CGRect)')
    assert '!GlassBackgroundView.useCustomGlassImpl, Self.self != MaskedGlassBackgroundView.self' in setup
    assert 'self.legacyView = LegacyGlassView(' in setup
    assert 'GlassBackgroundView.useCustomGlassImpl =' not in background + masked_panel + setup
    backing_frames = block(material, 'fileprivate func updateBackingFrames(')
    assert 'apply(backdrop, bounds)' in backing_frames
    assert 'apply(foreground.layer, expanded)' in backing_frames
    assert 'let backdropLayer: CALayer?' in (components / 'GlassBackgroundComponent/Sources/LegacyGlassView.swift').read_text()
    update_panel = block(glass_node, 'func updatePanel(in bounds:')
    assert update_panel.index('self.panel.updateMaterialFrames(') < update_panel.index('self.panel.update(')
    assert 'let panel = MaskedGlassBackgroundView()' in glass_node
    assert 'tintColor: .init(kind: .untinted), isInteractive: false' in glass_node
    assert '.mask =' not in code_view(glass_node)
    # Check the iOS comparison on synthetic scanlines even on hosts without UIKit.
    pixel_test = (background_module / 'Tests/NagramiXMessagePanelGlassTests.swift').read_text()
    measurement = '\n'.join(next(line.strip() for line in pixel_test.splitlines()
                                 if line.strip().startswith(prefix)) for prefix in (
        'let difference = zip(body, control)', 'let jump = zip(difference, difference.dropFirst())',
    ))
    assert 'if jump > 3.0 {' in pixel_test
    assert 'animator.setAnimationProgress(0.5)' in pixel_test
    assert 'XCTAssertLessThan(delta, 4.0' in pixel_test
    assert 'testInteractiveGlassUsesTheListBoundsOnEverySample()' in pixel_test
    assert 'try self.checkVisibleEdges(image: settled' in pixel_test
    assert 'try self.checkVisibleEdges(image: image' in pixel_test
    assert 'XCTAssertTrue(backdrop.view.mask === mask)' in pixel_test
    assert 'XCTAssertNil(glass.panel.mask)' in pixel_test
    assert 'A glass rectangle overlaps a neighbouring message' in pixel_test
    assert 'backdrop.updateFrame(target, animator: animator)' in pixel_test
    assert 'mask.shapeView.layer' in pixel_test
    assert 'XCTAssertTrue(actual === stock)' in pixel_test
    assert 'testGlassFillsAWindowAfterScrollingALongMessage()' in pixel_test
    assert 'testOnlyTelegramMaskDefinesGlassCornersAndTail()' in pixel_test
    assert 'XCTAssertEqual(hasInk, tail,' in pixel_test
    assert 'XCTAssertTrue(glass.panel.transitionView === previous)' in pixel_test
    assert 'oldHeight - scroll.bounds.height / 2' in pixel_test
    assert 'glass.panel.layer.frame = NagramiXGlassBubbleBackgroundNode.materialFrame(' in pixel_test
    assert 'Glass missing behind the voice transcript' in pixel_test
    resize_cases = block(pixel_test, 'for (index, size) in sizes.enumerated()')
    assert 'let reference = MaskedGlassBackgroundView()' in resize_cases
    assert 'Missing glass on the right after a live resize' in resize_cases
    assert 'XCTAssertTrue(backdrop.clipsToBounds)' in resize_cases
    assert 'BubbleTearTailInsets' not in code_view(glass_node)
    glass_code = code_view(glass_node + '\n' + backdrop)
    assert all(symbol not in glass_code for symbol in (
        'SharedDisplayLinkDriver', 'beginGlassResize', 'animateGlass', 'renewNativeView', 'onSample:',
        'UIViewPropertyAnimator', 'UIVisualEffectView', 'UIGlassEffect', 'messageBubbleImage',
        'makeFreeBackground', 'CAGradientLayer', 'NagramiXGlassRim', 'messageBubbleArguments', 'UIGraphicsImageRenderer', 'stretchableImage',
    ))
    # Exercise the actual Telegram radius calculation, tab material and surface selection.
    images = (source / 'submodules/TelegramPresentationData/Sources/ChatMessageBubbleImages.swift').read_text()
    bubble_geometry = '\n'.join((
        block(images, 'public enum MessageBubbleImageNeighbors'),
        block(images, 'public func messageBubbleArguments('),
    )).replace('public ', '')
    tint = block(material, 'public struct TintColor:')
    panel_api = '\n'.join((
        block(material, 'public struct CornerRadii:'),
        tint[:tint.index('        func nativeEffect(')] + block(tint, 'func nativeEffect(') + '\n    }',
        block(block(material, 'public class GlassBackgroundView: UIView'), 'public var transitionView: UIView'),
    )).replace('public ', '')
    mask_selector = block(background, 'public func bubbleMaskForType(')
    mask_images = '\n'.join(
        f'let {name} = UIImage(name: "{name}")'
        for name in sorted(set(re.findall(r'graphics\.(\w+MaskImage)', mask_selector)))
    )
    initial_opacity = next(line.strip() for line in background.splitlines() if 'imageView.alpha = self.nagramiXFillOpacity' in line)
    mask_code = block((background_module / 'Sources/ChatMessageBackgroundTear.swift').read_text(),
                      'public final class BubbleBackdropMaskView: UIView')
    mask_frames = '\n'.join(block(mask_code, 'func updateFrame(_ frame: CGRect, ' + method) for method in (
        'animator: ControlledTransitionAnimator', 'transition: ContainedViewLayoutTransition', 'transition: CombinedTransition',
    ))
    display = (source / 'submodules/Display/Source/ContainedViewLayoutTransition.swift').read_text()
    native = block(display, 'public final class NativeAnimator: ControlledTransitionAnimator')
    # Drive Telegram's actual property sampling and replacement logic. Swift
    # Foundation on Linux lacks UIKit's NSValue(cgRect:) boxing.
    samples = '\n'.join((
        block(display, 'protocol AnyValueProviding {'),
        block(display, 'final class ControlledTransitionProperty {'),
        block(display, 'extension CGFloat: AnyValueProviding {'),
        block(display, 'extension CGPoint: AnyValueProviding {'),
        block(display, 'extension CGSize: AnyValueProviding {'),
        block(display, 'extension CGRect: AnyValueProviding {'),
    ))
    samples = re.sub(r'nsValue: NSValue\(cg(?:Rect|Point|Size): self\)', 'nsValue: self', samples)
    samples = samples.replace('nsValue: self as NSNumber', 'nsValue: self')
    methods = '\n'.join(block(native, name) for name in (
        'func merge(with other: NativeAnimator', 'public func finishAnimation()',
        'private func add(animation: ControlledTransitionProperty)',
        'public func updatePosition(layer: CALayer, position:', 'public func updateBounds(layer: CALayer, bounds:',
        'public func updateFrame(layer: CALayer, frame:',
    )).replace('public func finishAnimation()', 'func finishAnimation()').replace('public func ', 'override func ')
    assert 'animation.update(at: mappedFraction)' in block(native, 'public func setAnimationProgress(')
    assert 'onBoundsSample' not in display
    fixture = (fixture.replace('// SETTINGS_MODEL', model)
               .replace('// CONTROLLED_SAMPLES', samples)
               .replace('// NATIVE_ANIMATOR', methods)
               .replace('// BACKGROUND_PROPERTIES', background_properties)
               .replace('// BACKDROP_PROPERTIES', backdrop_properties)
               .replace('// INITIAL_IMAGE_OPACITY', initial_opacity)
               .replace('// GLASS_NODE', glass_node)
               .replace('// BUBBLE_GEOMETRY', bubble_geometry)
               .replace('// PANEL_API', panel_api)
               .replace('// BACKING_FRAMES', backing_frames)
               .replace('// MASKED_PANEL_CLASS', masked_panel.replace('public ', ''))
               .replace('// MASK_FRAMES', mask_frames)
               .replace('// LINE_MEASUREMENT', measurement)
               .replace('// MASK_IMAGES', mask_images)
               .replace('// MASK_SELECTOR', mask_selector.replace('public func', 'func', 1))
               .replace('// SET_TYPE', render_backdrop.replace('public func', 'func', 1))
               .replace('// UPDATE_CONTENT', block(backdrop, 'func updateContent('))
               .replace('// UPDATE_FRAMES', update_frames)
               .replace('// TEXT_FOOTER_MEASUREMENT', text_footer_measurement)
               .replace('// FOOTER_TYPES', footer_types)
               .replace('// FOOTER_LAYOUT', footer_layout)
               .replace('// BUBBLE_WIDTH', bubble_width)
               .replace('// HISTORY_OBSERVER', observer))

    swift_paths = (plan['outputs'].keys() | geometry['outputs'].keys() | reaction_footer['outputs'].keys()
                   | long_send['outputs'].keys() | surface_resize['outputs'].keys() | final_layout['outputs'].keys()
                   | tails['outputs'].keys() | motion['outputs'].keys() | transcript['outputs'].keys() | glass_mask['outputs'].keys()
                   | shared['outputs'].keys())
    run([swiftc, '-frontend', '-parse', *(source / path for path in sorted(swift_paths) if path.endswith('.swift'))])
    with tempfile.TemporaryDirectory(prefix='nagramix-message-translucency-') as name:
        work = Path(name)
        path = work / 'MessageTranslucency.swift'
        path.write_text(fixture)
        env = dict(os.environ, XDG_CONFIG_HOME=str(work / 'prefs'))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            suite = 'NagramiXMessageTranslucency-' + uuid.uuid4().hex
            for scenario in ('fresh', 'read-glass', 'read-translucent', 'read-off'):
                run([binary, scenario, suite], env=env, timeout=30)
            print(f'{mode}: long edits, expanding quotes, resize completion, eight consecutive voices, interrupted resize recovery, voice and round-video transcript reversal in all three styles, both list backends, shared mask and material animation, standard send, first-visible glass masks, equal-size tail changes, mask recovery, send, preview and delete sequences with one tail per group, video mask handoff, chat and channel geometry, reaction resize, reuse, theme updates and cold settings passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
