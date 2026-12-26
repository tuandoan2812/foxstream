// Colour copies that need the NVN view format rather than a VkImage's backing
// format. Included by vka_exec.c after level_size; no shader-chain change.
#ifndef VKA_T2TCOLOUR_H
#define VKA_T2TCOLOUR_H
static struct {
    VkDescriptorSetLayout dsl;
    VkPipelineLayout lay;
    VkShaderModule vs, fs;
    VkSampler sampler[2];
    struct { VkFormat fmt; VkPipeline p; } pipe[16];
    unsigned n;
} g_ccopy;

static VkPipeline ccopy_pipeline(VkFormat fmt) {
    for (unsigned i = 0; i < g_ccopy.n; i++) if (g_ccopy.pipe[i].fmt == fmt) return g_ccopy.pipe[i].p;
    if (!V.push_desc || g_ccopy.n == 16) return VK_NULL_HANDLE;
    if (!g_ccopy.lay) {
        VkDescriptorSetLayoutBinding b = {0, VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1, VK_SHADER_STAGE_FRAGMENT_BIT, NULL};
        VkDescriptorSetLayoutCreateInfo di = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .flags = VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR, .bindingCount = 1, .pBindings = &b};
        VkPushConstantRange pc = {VK_SHADER_STAGE_VERTEX_BIT, 0, 6 * sizeof(float)};
        VkShaderModuleCreateInfo vs = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof vka_rot_vert, .pCode = vka_rot_vert};
        VkShaderModuleCreateInfo fs = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof vka_rot_frag, .pCode = vka_rot_frag};
        if (vk.vkCreateDescriptorSetLayout(V.dev, &di, NULL, &g_ccopy.dsl)) return VK_NULL_HANDLE;
        VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &g_ccopy.dsl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pc};
        if (vk.vkCreateShaderModule(V.dev, &vs, NULL, &g_ccopy.vs) || vk.vkCreateShaderModule(V.dev, &fs, NULL, &g_ccopy.fs)) return VK_NULL_HANDLE;
        for (int i = 0; i < 2; i++) {
            VkSamplerCreateInfo si = {VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO, .magFilter = i ? VK_FILTER_LINEAR : VK_FILTER_NEAREST, .minFilter = i ? VK_FILTER_LINEAR : VK_FILTER_NEAREST,
                .mipmapMode = VK_SAMPLER_MIPMAP_MODE_NEAREST, .addressModeU = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE, .addressModeV = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE, .addressModeW = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE};
            if (vk.vkCreateSampler(V.dev, &si, NULL, &g_ccopy.sampler[i])) return VK_NULL_HANDLE;
        }
        if (vk.vkCreatePipelineLayout(V.dev, &li, NULL, &g_ccopy.lay)) return VK_NULL_HANDLE;
    }
    VkPipelineShaderStageCreateInfo st[2] = {
        {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT, .module = g_ccopy.vs, .pName = "main"},
        {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT, .module = g_ccopy.fs, .pName = "main"}};
    VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO, .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkPipelineViewportStateCreateInfo vp = {VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO, .viewportCount = 1, .scissorCount = 1};
    VkPipelineRasterizationStateCreateInfo rs = {VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO, .polygonMode = VK_POLYGON_MODE_FILL, .cullMode = VK_CULL_MODE_NONE, .lineWidth = 1};
    VkPipelineMultisampleStateCreateInfo ms = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, .rasterizationSamples = VK_SAMPLE_COUNT_1_BIT};
    VkPipelineColorBlendAttachmentState ba = {.colorWriteMask = 15};
    VkPipelineColorBlendStateCreateInfo bs = {VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO, .attachmentCount = 1, .pAttachments = &ba};
    VkDynamicState dyn[] = {VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR};
    VkPipelineDynamicStateCreateInfo ds = {VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO, .dynamicStateCount = 2, .pDynamicStates = dyn};
    VkPipelineRenderingCreateInfo ri = {VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO, .colorAttachmentCount = 1, .pColorAttachmentFormats = &fmt};
    VkGraphicsPipelineCreateInfo pi = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, .pNext = &ri, .stageCount = 2, .pStages = st, .pVertexInputState = &vi, .pInputAssemblyState = &ia,
        .pViewportState = &vp, .pRasterizationState = &rs, .pMultisampleState = &ms, .pColorBlendState = &bs, .pDynamicState = &ds, .layout = g_ccopy.lay};
    VkPipeline p = VK_NULL_HANDLE;
    VkResult r = vk.vkCreateGraphicsPipelines(V.dev, VK_NULL_HANDLE, 1, &pi, NULL, &p);
    if (r) { VRED_ONCE("colour copy view pipeline format %d: %d", fmt, r); return VK_NULL_HANDLE; }
    g_ccopy.pipe[g_ccopy.n++] = (typeof(g_ccopy.pipe[0])){fmt, p};
    return p;
}

// The sampled source view decodes sRGB, and an sRGB colour attachment encodes
// the result. Neither happens in a blit between the backing UNORM images.
static int t2t_colour_draw(vka_img *s, vka_img *d, VkFormat sf, VkFormat df, VkImageSubresourceLayers ss, VkImageSubresourceLayers ds,
                           int x0, int y0, int x1, int y1, VkRect2D dr, int linear) {
    if (!(s->usage & VK_IMAGE_USAGE_SAMPLED_BIT) || !(d->usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT) || s->depth > 1 || d->depth > 1 || !dr.extent.width || !dr.extent.height) return 0;
    if (s->img == d->img && ss.mipLevel == ds.mipLevel) return 0;
    VkPipeline p = ccopy_pipeline(df);
    if (!p) return 0;
    uint32_t sw, sh; level_size(s, ss.mipLevel, &sw, &sh);
    float pc[6] = {(float)(x1 - x0) / sw, 0, 0, (float)(y1 - y0) / sh, (float)x0 / sw, (float)y0 / sh};
    VkViewport vp = {(float)dr.offset.x, (float)dr.offset.y, (float)dr.extent.width, (float)dr.extent.height, 0, 1};
    vka_barrier(g_cb);
    for (uint32_t i = 0; i < ds.layerCount; i++) {
        VkImageView sv = vka_view(s, sf, VK_IMAGE_VIEW_TYPE_2D, VK_IMAGE_ASPECT_COLOR_BIT, ss.mipLevel, 1, ss.baseArrayLayer + i, 1, NULL);
        VkImageView dv = vka_view(d, df, VK_IMAGE_VIEW_TYPE_2D, VK_IMAGE_ASPECT_COLOR_BIT, ds.mipLevel, 1, ds.baseArrayLayer + i, 1, NULL);
        if (!sv || !dv) return 0;
        VkRenderingAttachmentInfo a = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO, .imageView = dv, .imageLayout = VK_IMAGE_LAYOUT_GENERAL, .loadOp = VK_ATTACHMENT_LOAD_OP_LOAD, .storeOp = VK_ATTACHMENT_STORE_OP_STORE};
        VkRenderingInfo ri = {VK_STRUCTURE_TYPE_RENDERING_INFO, .renderArea = dr, .layerCount = 1, .colorAttachmentCount = 1, .pColorAttachments = &a};
        VkDescriptorImageInfo ii = {g_ccopy.sampler[!!linear], sv, VK_IMAGE_LAYOUT_GENERAL};
        VkWriteDescriptorSet wr = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstBinding = 0, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, .pImageInfo = &ii};
        vk.vkCmdBeginRendering(g_cb, &ri);
        vk.vkCmdBindPipeline(g_cb, VK_PIPELINE_BIND_POINT_GRAPHICS, p);
        vk.vkCmdPushDescriptorSetKHR(g_cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_ccopy.lay, 0, 1, &wr);
        vk.vkCmdPushConstants(g_cb, g_ccopy.lay, VK_SHADER_STAGE_VERTEX_BIT, 0, sizeof pc, pc);
        vk.vkCmdSetViewport(g_cb, 0, 1, &vp); vk.vkCmdSetScissor(g_cb, 0, 1, &dr);
        vk.vkCmdDraw(g_cb, 3, 1, 0, 0);
        vk.vkCmdEndRendering(g_cb);
    }
    vka_dyn_invalidate();
    return 1;
}
#endif
