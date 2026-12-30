//! Vulkan opened on one card: the instance, the validation layers, the device
//! and its queue. Everything asked for is plain Vulkan 1.3, which AMD, NVIDIA
//! and Intel all have.

use std::ffi::{c_void, CStr};
use std::sync::atomic::{AtomicU32, Ordering};

use ash::{ext, khr, vk};

use crate::advice;
use crate::rays::NEEDED;

pub type Error = Box<dyn std::error::Error>;

/// How many times the validation layers have complained: one is a failure.
static COMPLAINTS: AtomicU32 = AtomicU32::new(0);

pub fn complaints() -> u32 {
    COMPLAINTS.load(Ordering::Relaxed)
}

const VALIDATION: &CStr = c"VK_LAYER_KHRONOS_validation";

/// Keeps other programs' layers out: overlays, and some that make pictures up,
/// get into anything that uses Vulkan. Call it before anything else.
pub fn keep_others_out() {
    std::env::set_var("VK_LOADER_LAYERS_DISABLE", "~implicit~");
    // Mesa's own, for whoever has them set for their games.
    for name in ["MANGOHUD", "ENABLE_VKBASALT", "RADV_PERFTEST"] {
        std::env::remove_var(name);
    }
    // In a laptop with two cards, NVIDIA's only shows what it draws in a window of X11 if it is
    // asked to like this. Nobody else reads it.
    std::env::set_var("__NV_PRIME_RENDER_OFFLOAD", "1");
}

unsafe extern "system" fn complain(
    severity: vk::DebugUtilsMessageSeverityFlagsEXT,
    _kind: vk::DebugUtilsMessageTypeFlagsEXT,
    data: *const vk::DebugUtilsMessengerCallbackDataEXT<'_>,
    _user: *mut c_void,
) -> vk::Bool32 {
    // SAFETY: Vulkan gives a valid message for as long as the call lasts.
    let message = unsafe { data.as_ref().and_then(|data| data.message_as_c_str()) };
    if severity.intersects(
        vk::DebugUtilsMessageSeverityFlagsEXT::WARNING
            | vk::DebugUtilsMessageSeverityFlagsEXT::ERROR,
    ) {
        COMPLAINTS.fetch_add(1, Ordering::Relaxed);
        eprintln!("VULKAN: {}", message.unwrap_or(c"").to_string_lossy());
    }
    vk::FALSE
}

/// A card that can be chosen.
#[derive(Clone, Debug)]
pub struct Card {
    pub handle: vk::PhysicalDevice,
    pub name: String,
    pub driver: String,
    /// Where it is on the bus, which is what tells two of the same kind apart.
    pub bus: Option<String>,
    pub version: u32,
    /// Its maker, by its number on the PCI bus.
    pub vendor: u32,
    pub integrated: bool,
}

pub struct Gpu {
    /// The library itself: without it, nothing below can be called.
    _entry: ash::Entry,
    pub instance: ash::Instance,
    messenger: Option<(ext::debug_utils::Instance, vk::DebugUtilsMessengerEXT)>,
    pub card: Card,
    pub device: ash::Device,
    pub family: u32,
    pub queue: vk::Queue,
    /// Nanoseconds in each tick of the card's clock; and the bits it has, that aren't always all
    /// of a number: past them it begins again.
    pub tick: f32,
    pub clock: u64,
    /// How the depth of several samples becomes one: the nearest, for a point
    /// on an edge to be as far as the thing in front, or the first where the
    /// card can't.
    pub nearest: vk::ResolveModeFlags,
    /// What rays are traced with, when they are asked for: see `rays.rs`. And how
    /// far apart the card wants the room it works in to start.
    pub rays: Option<khr::acceleration_structure::Device>,
    pub scratch_step: u64,
}

/// Vulkan itself, with the validation layers if asked for.
pub struct Vulkan {
    entry: ash::Entry,
    instance: ash::Instance,
    messenger: Option<(ext::debug_utils::Instance, vk::DebugUtilsMessengerEXT)>,
}

impl Vulkan {
    pub fn open(window_extensions: &[*const i8], validate: bool) -> Result<Self, Error> {
        // SAFETY: the system's own Vulkan loader, kept for as long as `entry`.
        let entry = unsafe { ash::Entry::load() }
            .map_err(|_| "Vulkan isn't installed here: there is no libvulkan.so.1")?;
        let about = vk::ApplicationInfo::default()
            .application_name(c"silux_gpu")
            .engine_name(c"silux_gpu")
            .api_version(vk::API_VERSION_1_3);
        let mut extensions = window_extensions.to_vec();
        let mut layers = Vec::new();
        if validate {
            // SAFETY: nothing but a list is asked for.
            let there = unsafe { entry.enumerate_instance_layer_properties()? };
            if !there
                .iter()
                .any(|layer| layer.layer_name_as_c_str() == Ok(VALIDATION))
            {
                return Err("the validation layers aren't installed".into());
            }
            layers.push(VALIDATION.as_ptr());
            extensions.push(ext::debug_utils::NAME.as_ptr());
            extensions.push(ext::validation_features::NAME.as_ptr());
        }
        // What works by chance on one maker's card and not on another's is
        // nearly always a matter of synchronization.
        let checks = [vk::ValidationFeatureEnableEXT::SYNCHRONIZATION_VALIDATION];
        let mut features =
            vk::ValidationFeaturesEXT::default().enabled_validation_features(&checks);
        let mut asked = vk::InstanceCreateInfo::default()
            .application_info(&about)
            .enabled_extension_names(&extensions)
            .enabled_layer_names(&layers);
        if validate {
            asked = asked.push_next(&mut features);
        }
        // SAFETY: everything `asked` points to is alive until the call ends.
        let instance = unsafe { entry.create_instance(&asked, None)? };
        let messenger = if validate {
            let debug = ext::debug_utils::Instance::new(&entry, &instance);
            let wanted = vk::DebugUtilsMessengerCreateInfoEXT::default()
                .message_severity(
                    vk::DebugUtilsMessageSeverityFlagsEXT::WARNING
                        | vk::DebugUtilsMessageSeverityFlagsEXT::ERROR,
                )
                .message_type(
                    vk::DebugUtilsMessageTypeFlagsEXT::GENERAL
                        | vk::DebugUtilsMessageTypeFlagsEXT::VALIDATION
                        | vk::DebugUtilsMessageTypeFlagsEXT::PERFORMANCE,
                )
                .pfn_user_callback(Some(complain));
            // SAFETY: the callback is a plain function that is always there.
            let made = unsafe { debug.create_debug_utils_messenger(&wanted, None)? };
            Some((debug, made))
        } else {
            None
        };
        Ok(Self {
            entry,
            instance,
            messenger,
        })
    }

    pub fn entry(&self) -> &ash::Entry {
        &self.entry
    }

    pub fn instance(&self) -> &ash::Instance {
        &self.instance
    }

    /// The real cards that reach Vulkan 1.3. The processor posing as one is
    /// never among them, however much it says it can do.
    pub fn cards(&self) -> Result<Vec<Card>, Error> {
        let mut found = Vec::new();
        // SAFETY: only questions, to an instance that is alive.
        unsafe {
            for handle in self.instance.enumerate_physical_devices()? {
                let plain = self.instance.get_physical_device_properties(handle);
                if plain.device_type == vk::PhysicalDeviceType::CPU
                    || plain.api_version < vk::API_VERSION_1_3
                {
                    continue;
                }
                let on_bus = self
                    .instance
                    .enumerate_device_extension_properties(handle)?
                    .iter()
                    .any(|each| each.extension_name_as_c_str() == Ok(ext::pci_bus_info::NAME));
                let mut driver = vk::PhysicalDeviceDriverProperties::default();
                let mut bus = vk::PhysicalDevicePCIBusInfoPropertiesEXT::default();
                let mut all = vk::PhysicalDeviceProperties2::default().push_next(&mut driver);
                if on_bus {
                    all = all.push_next(&mut bus);
                }
                self.instance
                    .get_physical_device_properties2(handle, &mut all);
                let text = |name: Result<&CStr, _>| {
                    name.map(|name| name.to_string_lossy().into_owned())
                        .unwrap_or_default()
                };
                found.push(Card {
                    handle,
                    name: text(plain.device_name_as_c_str()),
                    driver: format!(
                        "{} {}",
                        text(driver.driver_name_as_c_str()),
                        text(driver.driver_info_as_c_str())
                    ),
                    bus: on_bus.then(|| {
                        format!(
                            "{:04x}:{:02x}:{:02x}.{:x}",
                            bus.pci_domain, bus.pci_bus, bus.pci_device, bus.pci_function
                        )
                    }),
                    version: plain.api_version,
                    vendor: plain.vendor_id,
                    integrated: plain.device_type == vk::PhysicalDeviceType::INTEGRATED_GPU,
                });
            }
        }
        // A card of its own before the one inside the processor.
        found.sort_by_key(|card| card.integrated);
        Ok(found)
    }

    /// What there is to tell of each card before anything is asked of it: see `advice.rs`.
    pub fn about(&self) -> Result<Vec<advice::Card>, Error> {
        let one = |card: &Card| -> Result<advice::Card, Error> {
            // SAFETY: only a question, to an instance that is alive.
            let memory = unsafe {
                self.instance
                    .get_physical_device_memory_properties(card.handle)
            };
            let heaps = memory.memory_heaps_as_slice().iter();
            let own = heaps.filter(|heap| heap.flags.contains(vk::MemoryHeapFlags::DEVICE_LOCAL));
            Ok(advice::Card {
                bus: card.bus.clone(),
                name: card.name.clone(),
                driver: card.driver.clone(),
                memory: own.map(|heap| heap.size).max().unwrap_or_default(),
                integrated: card.integrated,
                rays: self.traces(card)?,
                emulates: self.emulates(card)?,
                lacks: self.lacks(card),
            })
        };
        self.cards()?.iter().map(one).collect()
    }

    /// Of what `device` asks for whatever the level, what this card doesn't have, as Vulkan
    /// calls it. Any that reaches 1.3 has the rest.
    fn lacks(&self, card: &Card) -> Vec<String> {
        let mut one = vk::PhysicalDeviceVulkan11Features::default();
        let mut two = vk::PhysicalDeviceVulkan12Features::default();
        let mut all = vk::PhysicalDeviceFeatures2::default()
            .push_next(&mut one)
            .push_next(&mut two);
        // SAFETY: as above, and what is chained is alive until the call ends.
        unsafe {
            self.instance
                .get_physical_device_features2(card.handle, &mut all)
        };
        let plain = all.features;
        let asked = [
            (plain.sampler_anisotropy, "samplerAnisotropy"),
            (plain.independent_blend, "independentBlend"),
            (plain.image_cube_array, "imageCubeArray"),
            (plain.texture_compression_bc, "textureCompressionBC"),
            (one.shader_draw_parameters, "shaderDrawParameters"),
            (two.descriptor_indexing, "descriptorIndexing"),
            (two.runtime_descriptor_array, "runtimeDescriptorArray"),
            (
                two.shader_sampled_image_array_non_uniform_indexing,
                "shaderSampledImageArrayNonUniformIndexing",
            ),
            (
                two.descriptor_binding_partially_bound,
                "descriptorBindingPartiallyBound",
            ),
            (
                two.descriptor_binding_sampled_image_update_after_bind,
                "descriptorBindingSampledImageUpdateAfterBind",
            ),
            (two.buffer_device_address, "bufferDeviceAddress"),
            (two.scalar_block_layout, "scalarBlockLayout"),
            (two.host_query_reset, "hostQueryReset"),
        ];
        let gone = asked.iter().filter(|(there, _)| *there != vk::TRUE);
        gone.map(|(_, name)| (*name).to_owned()).collect()
    }

    /// Whether the rays it says it traces, it traces with no hardware for it: see
    /// `advice::emulates`.
    fn emulates(&self, card: &Card) -> Result<bool, Error> {
        const NVIDIA: u32 = 0x10de;
        if card.vendor != NVIDIA || !self.traces(card)? {
            return Ok(false);
        }
        // SAFETY: only a question, to an instance that is alive.
        let there = unsafe {
            self.instance
                .enumerate_device_extension_properties(card.handle)?
        };
        let meshes = there.iter().any(|each| {
            let name = each.extension_name_as_c_str();
            name == Ok(ash::nv::mesh_shader::NAME) || name == Ok(ext::mesh_shader::NAME)
        });
        Ok(advice::emulates(&card.name, meshes))
    }

    /// Whether a card can trace rays the way they are traced here.
    fn traces(&self, card: &Card) -> Result<bool, Error> {
        // SAFETY: only questions, to an instance that is alive.
        let (there, able) = unsafe {
            (
                self.instance
                    .enumerate_device_extension_properties(card.handle)?,
                self.instance.get_physical_device_features(card.handle),
            )
        };
        // Some of what they find is written to images of one number and of two: see `cast.rs`.
        let writes = able.shader_storage_image_extended_formats == vk::TRUE;
        Ok(writes
            && NEEDED.iter().all(|name| {
                there
                    .iter()
                    .any(|each| each.extension_name_as_c_str() == Ok(name))
            }))
    }

    /// The device, on the card at `bus` or, without one, on the first that can show what it draws
    /// in that `window`, if it is for one. With `rays`, one that traces them.
    pub fn device(
        self,
        bus: Option<&str>,
        window: Option<(&khr::surface::Instance, vk::SurfaceKHR)>,
        rays: bool,
    ) -> Result<Gpu, Error> {
        let mut cards = self.cards()?;
        if let Some((surfaces, surface)) = window {
            // The drawing one is the first of its queues in all there are: see `family` below.
            // SAFETY: only a question about a surface that is alive.
            cards.sort_by_key(|card| unsafe {
                !surfaces
                    .get_physical_device_surface_support(card.handle, 0, surface)
                    .unwrap_or_default()
            });
        }
        let to_window = window.is_some();
        let card = match bus {
            Some(bus) => cards
                .into_iter()
                .find(|card| card.bus.as_deref() == Some(bus)),
            None => cards.into_iter().next(),
        }
        .ok_or("no graphics card here reaches Vulkan 1.3")?;
        // SAFETY: only questions, to an instance that is alive.
        let (families, properties) = unsafe {
            (
                self.instance
                    .get_physical_device_queue_family_properties(card.handle),
                self.instance.get_physical_device_properties(card.handle),
            )
        };
        let gone = self.lacks(&card);
        if !gone.is_empty() {
            return Err(format!("this graphics card lacks {}", gone.join(", ")).into());
        }
        if rays && !self.traces(&card)? {
            return Err(format!("{} doesn't trace rays with this driver", card.name).into());
        }
        let mut more = vk::PhysicalDeviceVulkan12Properties::default();
        let mut traced = vk::PhysicalDeviceAccelerationStructurePropertiesKHR::default();
        let mut all = vk::PhysicalDeviceProperties2::default().push_next(&mut more);
        if rays {
            all = all.push_next(&mut traced);
        }
        // SAFETY: as above.
        unsafe {
            self.instance
                .get_physical_device_properties2(card.handle, &mut all)
        };
        // Depth is reversed here: the most is the nearest.
        let nearest = vk::ResolveModeFlags::MAX;
        let nearest = if more.supported_depth_resolve_modes.contains(nearest) {
            nearest
        } else {
            vk::ResolveModeFlags::SAMPLE_ZERO
        };
        let both = vk::QueueFlags::GRAPHICS | vk::QueueFlags::COMPUTE;
        let family = families
            .iter()
            .position(|family| family.queue_flags.contains(both))
            .ok_or("the card has no queue to draw with")? as u32;
        let first = [1.0];
        let queues = [vk::DeviceQueueCreateInfo::default()
            .queue_family_index(family)
            .queue_priorities(&first)];
        let mut extensions = Vec::new();
        if to_window {
            extensions.push(khr::swapchain::NAME.as_ptr());
        }
        if rays {
            extensions.extend(NEEDED.map(std::ffi::CStr::as_ptr));
        }
        // SAFETY: only a question, to an instance that is alive.
        let has = unsafe { self.instance.get_physical_device_features(card.handle) };
        let plain = vk::PhysicalDeviceFeatures::default()
            // The museum has more corners than a card without this has to know how to count.
            .full_draw_index_uint32(has.full_draw_index_uint32 == vk::TRUE)
            .sampler_anisotropy(true)
            .independent_blend(true)
            .image_cube_array(true)
            .texture_compression_bc(true)
            .shader_storage_image_extended_formats(rays);
        let mut one = vk::PhysicalDeviceVulkan11Features::default().shader_draw_parameters(true);
        let mut two = vk::PhysicalDeviceVulkan12Features::default()
            .descriptor_indexing(true)
            .runtime_descriptor_array(true)
            .shader_sampled_image_array_non_uniform_indexing(true)
            .descriptor_binding_partially_bound(true)
            .descriptor_binding_sampled_image_update_after_bind(true)
            .buffer_device_address(true)
            .scalar_block_layout(true)
            .host_query_reset(true);
        let mut three = vk::PhysicalDeviceVulkan13Features::default()
            .dynamic_rendering(true)
            .synchronization2(true)
            .shader_demote_to_helper_invocation(true)
            .maintenance4(true);
        let mut built = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default()
            .acceleration_structure(true);
        let mut asking = vk::PhysicalDeviceRayQueryFeaturesKHR::default().ray_query(true);
        let mut asked = vk::DeviceCreateInfo::default()
            .queue_create_infos(&queues)
            .enabled_extension_names(&extensions)
            .enabled_features(&plain)
            .push_next(&mut one)
            .push_next(&mut two)
            .push_next(&mut three);
        if rays {
            asked = asked.push_next(&mut built).push_next(&mut asking);
        }
        // SAFETY: everything `asked` points to is alive until the call ends.
        let device = unsafe { self.instance.create_device(card.handle, &asked, None)? };
        let with = rays.then(|| khr::acceleration_structure::Device::new(&self.instance, &device));
        // SAFETY: that queue was just asked for.
        let queue = unsafe { device.get_device_queue(family, 0) };
        Ok(Gpu {
            _entry: self.entry,
            instance: self.instance,
            messenger: self.messenger,
            card,
            device,
            family,
            queue,
            tick: properties.limits.timestamp_period,
            clock: families
                .get(family as usize)
                .and_then(|family| 1u64.checked_shl(family.timestamp_valid_bits))
                .map_or(u64::MAX, |past| past - 1),
            nearest,
            rays: with,
            scratch_step: u64::from(traced.min_acceleration_structure_scratch_offset_alignment)
                .max(256),
        })
    }
}

impl Gpu {
    pub fn wait(&self) {
        // SAFETY: the device is alive. A lost one has nothing left to wait for.
        let _ = unsafe { self.device.device_wait_idle() };
    }

    /// The last thing: whatever was made with the device has to be gone.
    pub fn close(self) {
        self.wait();
        // SAFETY: nothing made with them is left, as asked above.
        unsafe {
            self.device.destroy_device(None);
            if let Some((debug, messenger)) = self.messenger {
                debug.destroy_debug_utils_messenger(messenger, None);
            }
            self.instance.destroy_instance(None);
        }
    }
}
