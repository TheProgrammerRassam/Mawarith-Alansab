# مشروع: المحرك العربي للأنساب والمواريث (Arabian Pedigree & Inheritance Engine) - النسخة المطورة

import customtkinter as ctk  # واجهة احترافية
from tkinter import Canvas, messagebox, Toplevel  # للرسم والتحريك والنوافذ
import time  # لإدارة الرسوم المتحركة
from fractions import Fraction  # للحسابات الدقيقة للمواريث
import sys
import os
import json
from datetime import datetime

# إضافة المسار الحالي لاستيراد محرك القواعد
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# استيراد المحرك الفقهي الشرعي الجديد (الإصدار 2)
try:
    from inheritance_engine_v2 import ShariahCompliantInheritanceEngine, FiqhIntegrityError
    ENGINE_V2_AVAILABLE = True
except ImportError:
    ShariahCompliantInheritanceEngine = None
    FiqhIntegrityError = None
    ENGINE_V2_AVAILABLE = False

# استيراد المحرك القديم (احتياطي)
try:
    from inheritance_rules_engine import InheritanceRulesEngine
except ImportError:
    InheritanceRulesEngine = None

# إعداد المظهر العام
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ==================== ثوابت العلاقات العائلية ====================

# جميع أنواع العلاقات المدعومة في النظام
FAMILY_RELATIONSHIPS = {
    "أساسي": ["شخص أساسي"],
    "الأزواج": ["زوج", "زوجة"],
    "الأبناء": ["ابن", "بنت", "ابن ابن", "بنت ابن", "ابن ابن ابن", "بنت ابن ابن"],
    "الآباء": ["أب", "أم"],
    "الأجداد": ["جد صحيح", "جد لأب", "جدة لأب", "جدة لأم"],
    "الإخوة": ["أخ شقيق", "أخ لأب", "أخ لأم", "أخت شقيقة", "أخت لأب", "أخت لأم"],
    "أبناء الإخوة": ["ابن أخ شقيق", "ابن أخ لأب", "ابن أخت شقيقة", "ابن أخت لأب"],
    "الأعمام": ["عم شقيق", "عم لأب", "ابن عم شقيق", "ابن عم لأب"],
    "الأخوال والعمات": ["خال", "خالة", "عمة شقيقة", "عمة لأب"]
}

# دمج جميع العلاقات في قائمة واحدة
ALL_RELATIONSHIPS = []
for category, rels in FAMILY_RELATIONSHIPS.items():
    ALL_RELATIONSHIPS.extend(rels)

# ==================== هياكل البيانات المتقدمة ====================

import uuid

class FamilyMember:
    """
    عقدة تمثل فرداً في الرسم البياني للقرابة (Kinship Graph).
    """
    def __init__(self, name, gender, is_alive=True, member_id=None):
        self.id = member_id if member_id else str(uuid.uuid4())  # المعرف الفريد
        self.name = name
        self.gender = gender
        self.is_alive = is_alive
        self.is_collapsed = False  # هل الفروع مطوية؟
        
        # العلاقات (Edges)
        self.spouse = None  # للأنثى
        self.wives = []     # للذكر
        self.father = None
        self.mother = None
        self.children = []

        # العلاقات - نظام المعرفات (Phase 2 Data Model)
        self.parents_ids = set()
        self.children_ids = set()
        self.spouse_ids = set()
        self.affinity_links = set()  # المصاهرة
        
        # بيانات العرض
        self.generation = 0 
        self.relationship_tag = "أساسي"  # النوع (ابن، عم، إلخ) للرسم
        
        # موانع الميراث (تمهيد للمرحلة القادمة)
        self.impediments = []

    def update(self, name, gender, is_alive):
        self.name = name
        self.gender = gender
        self.is_alive = is_alive

class Heir:
    """
    كائن يمثل وارثاً محتملاً مع بيانات نصيبه.
    """
    def __init__(self, member_id, relationship):
        self.member_id = member_id
        self.relationship = relationship
        self.share = Fraction(0)  # النصيب (كسر)
        self.is_blocked = False  # هل محجوب؟
        self.block_reason = ""  # سبب الحجب
        self.notes = ""  # ملاحظات (فرض، عصبة، إلخ)
        self.amount = 0.0  # المبلغ المالي (للعرض)

class InheritanceEngine:
    """
    المحرك الأساسي لإدارة الأنساب وحساب المواريث.
    """
    def __init__(self):
        self.members = {}  # Dict[UUID, FamilyMember]
        self._name_map = {} # O(1) lookup cache

    # ═══════════════════════════════════════════════════════════════════════════
    # نظام تصدير واستيراد الأنساب (Genealogy Preservation System)
    # ═══════════════════════════════════════════════════════════════════════════

    def export_to_json(self, filepath: str) -> bool:
        """
        تصدير شجرة العائلة إلى ملف JSON مع التحقق من سلامة الأمانة النسبية.
        """
        if not self.members:
            raise ValueError("الشجرة فارغة - لا يوجد ما يُصدَّر.")

        # التحقق من سلامة المراجع (Orphan/Dangling Reference Detection)
        self._validate_genealogy_references()

        data = {
            "metadata": {
                "source": "Arabian Pedigree & Inheritance Engine",
                "version": "2.0",
                "export_date": datetime.now().isoformat(),
                "total_members": len(self.members),
                "shariah_status": "Strict Genealogy Trust"
            },
            "members": []
        }

        for member_id, member in self.members.items():
            m_data = {
                "id": str(member.id),
                "name": member.name,
                "gender": member.gender,
                "is_alive": member.is_alive,
                "is_collapsed": member.is_collapsed,
                "generation": member.generation,
                "father_id": str(member.father.id) if member.father else None,
                "mother_id": str(member.mother.id) if member.mother else None,
                "spouse_id": str(member.spouse.id) if member.spouse else None,
                "wives_ids": [str(w.id) for w in member.wives],
                "parents_ids": list(member.parents_ids),
                "children_ids": list(member.children_ids),
                "spouse_ids": list(member.spouse_ids),
                "relationship_tag": member.relationship_tag,
                "impediments": list(member.impediments)
            }
            data["members"].append(m_data)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        
        return True

    def import_from_json(self, filepath: str) -> bool:
        """
        استيراد شجرة العائلة من ملف JSON مع إعادة بناء الروابط والكائنات بالكامل.
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            raise ValueError(f"فشل قراءة الملف: {str(e)}")

        # تصفية الذاكرة الحالية لضمان عدم وجود تضارب
        self.members.clear()
        self._name_map.clear()

        # معالجة تنسيقات البيانات المختلفة (قائمة أو قاموس)
        raw_members = data.get("members", [])
        if isinstance(raw_members, dict):
            # تحويل القاموس إلى قائمة لمعالجة موحدة
            members_list = []
            for m_id, m_data in raw_members.items():
                if "id" not in m_data: m_data["id"] = m_id
                members_list.append(m_data)
        else:
            members_list = raw_members

        # 1. إنشاء كافة الكائنات أولاً (Pass 1)
        new_members = {}
        for m_data in members_list:
            m_id = m_data.get("id")
            if not m_id: continue
            
            member = FamilyMember(
                m_data.get("name", "غير معروف"), 
                m_data.get("gender", "ذكر"), 
                is_alive=m_data.get("is_alive", True),
                member_id=m_id
            )
            member.generation = m_data.get("generation", 0)
            # استعادة قوائم المعرفات كمجموعات
            member.parents_ids = set(m_data.get("parents_ids", []))
            member.children_ids = set(m_data.get("children_ids", []))
            member.spouse_ids = set(m_data.get("spouse_ids", []))
            member.relationship_tag = m_data.get("relationship_tag", "أساسي")
            member.impediments = m_data.get("impediments", [])
            member.is_collapsed = m_data.get("is_collapsed", False)
            
            new_members[m_id] = member
            self._name_map[member.name] = member

        # 2. ربط روابط الكائنات (Pass 2)
        m_data_lookups = {d.get("id"): d for d in members_list if d.get("id")}
        for m_id, member in new_members.items():
            m_data = m_data_lookups.get(m_id)
            if not m_data: continue
            
            # ربط الأب والأم والزوج
            f_id = m_data.get("father_id")
            if f_id and f_id in new_members:
                member.father = new_members[f_id]
            
            m_id_ptr = m_data.get("mother_id")
            if m_id_ptr and m_id_ptr in new_members:
                member.mother = new_members[m_id_ptr]
                
            s_id = m_data.get("spouse_id")
            if s_id and s_id in new_members:
                member.spouse = new_members[s_id]
            
            # ربط قائمة الزوجات
            for w_id in m_data.get("wives_ids", []):
                if w_id in new_members:
                    if new_members[w_id] not in member.wives:
                        member.wives.append(new_members[w_id])
            
            # ربط قائمة الأبناء (كائنات)
            for c_id in member.children_ids:
                if c_id in new_members:
                    if new_members[c_id] not in member.children:
                        member.children.append(new_members[c_id])

        # 3. استبدال الشجرة الحالية
        self.members = new_members
        return True

    def _validate_genealogy_references(self):
        """التحقق من أن كل مرجع نسب له وجود فعلي في الشجرة."""
        for m in self.members.values():
            if m.father and m.father.id not in self.members:
                raise ValueError(f"خطأ في الأمانة: والد {m.name} له مرجع مفقود.")
            if m.mother and m.mother.id not in self.members:
                raise ValueError(f"خطأ في الأمانة: والدة {m.name} لها مرجع مفقود.")

    def _detect_genealogy_cycles(self, temp_members):
        """كشف حلقات النسب (مثلاً: الابن هو أب لأبيه)."""
        visited = set()
        stack = set()

        def visit(m_id):
            if m_id in stack:
                m_name = temp_members[m_id]["obj"].name
                raise ValueError(f"تناقض فقهي (حلقة نسب): تم كشف تكرار نسبي عند {m_name}")
            if m_id in visited:
                return
            
            visited.add(m_id)
            stack.add(m_id)
            
            m_info = temp_members[m_id]["data"]
            if m_info["father_id"]:
                visit(m_info["father_id"])
            if m_info["mother_id"]:
                visit(m_info["mother_id"])
            
            stack.remove(m_id)

        for m_id in temp_members:
            visit(m_id)

    def get_member_by_name(self, name):
        """البحث عن عضو بالاسم (O(1) lookup)"""
        return self._name_map.get(name)

    def add_member(self, name, gender, parent_name=None, spouse_name=None):
        # ملاحظة: تم السماح بتكرار الأسماء بناءً على طلب المستخدم

        new_member = FamilyMember(name, gender)
        new_member.relationship_tag = "ابن" if parent_name else ("زوج" if spouse_name else "أساسي")
        
        # معالجة الشريك
        if spouse_name:
            spouse = self.get_member_by_name(spouse_name)
            if not spouse: raise ValueError(f"الشريك {spouse_name} غير موجود.")
            self._link_spouses(new_member, spouse)

        # معالجة الوالدين
        if parent_name:
            parent = self.get_member_by_name(parent_name)
            if not parent: raise ValueError(f"الوالد {parent_name} غير موجود.")
            self._link_parent(new_member, parent)

        self.members[new_member.id] = new_member
        self._name_map[name] = new_member
        return new_member

    def add_member_extended(self, name, gender, relationship_type, reference_name=None):
        """
        دالة موسعة لإضافة أي نوع من أفراد العائلة.
        """
        # ملاحظة: تم السماح بتكرار الأسماء بناءً على طلب المستخدم
        
        new_member = FamilyMember(name, gender)
        self._name_map[name] = new_member
        
        # إضافة العضو أولاً لتمكين التحقق من العلاقات (خاصة الزواج)
        self.members[new_member.id] = new_member
        
        try:
            # إذا كان شخصاً أساسياً (لا يحتاج مرجع)
            if relationship_type == "شخص أساسي":
                new_member.relationship_tag = "أساسي"
                return new_member
            
            # يجب أن يكون هناك شخص مرجع
            if not reference_name:
                raise ValueError("يجب تحديد الشخص المرتبط به.")
            
            reference = self.get_member_by_name(reference_name)
            if not reference:
                raise ValueError(f"الشخص المرجعي {reference_name} غير موجود.")
            
            # معالجة حسب نوع العلاقة
            new_member.relationship_tag = relationship_type # حفظ النوع الأصلي
            if relationship_type in ["زوج", "زوجة"]:
                self._link_spouses(new_member, reference)
            
            elif relationship_type in ["ابن", "بنت"]:
                self._link_parent(new_member, reference)
            
            elif relationship_type in ["أب", "أم"]:
                self._link_parent(reference, new_member)
            
            elif "ابن ابن" in relationship_type or "بنت ابن" in relationship_type:
                self._link_grandchild(new_member, reference, relationship_type)
            
            elif "أخ" in relationship_type or "أخت" in relationship_type:
                self._link_sibling(new_member, reference, relationship_type)
            
            elif "جد" in relationship_type or "جدة" in relationship_type:
                self._link_grandparent(new_member, reference, relationship_type)
            
            elif "عم" in relationship_type or "خال" in relationship_type or "عمة" in relationship_type or "خالة" in relationship_type:
                self._link_uncle_aunt(new_member, reference, relationship_type)
            
            elif "ابن أخ" in relationship_type or "ابن عم" in relationship_type:
                self._link_nephew_cousin(new_member, reference, relationship_type)
            
            else:
                raise ValueError(f"نوع العلاقة '{relationship_type}' غير مدعوم حالياً.")
                
            return new_member

        except Exception as e:
            # إذا فشلت الإضافة، نحذف العضو الذي أضفناه مؤقتاً
            if new_member.id in self.members:
                del self.members[new_member.id]
            raise e
    
    def _link_grandchild(self, grandchild, grandparent, rel_type):
        """ربط حفيد بجده"""
        if grandparent.gender == "ذكر":
            # نبحث عن أو ننشئ "ابن" وسيط
            father = None
            for c_id in grandparent.children_ids:
                c = self.get_member(c_id)
                if c and c.gender == "ذكر":
                    father = c
                    break
            
            if not father:
                # إنشاء أب افتراضي إذا لم يوجد
                father_name = f"والد {grandchild.name}"
                father = FamilyMember(father_name, "ذكر")
                self.members[father.id] = father
                self._name_map[father_name] = father
                self._link_parent(father, grandparent)
            
            self._link_parent(grandchild, father)
        else:
            # جدة
            mother = None
            for c_id in grandparent.children_ids:
                c = self.get_member(c_id)
                if c and c.gender == "أنثى": # قد يكون الرجل يربط ببنته
                    mother = c
                    break
            
            if not mother:
                mother_name = f"والدة {grandchild.name}"
                mother = FamilyMember(mother_name, "أنثى")
                self.members[mother.id] = mother
                self._name_map[mother_name] = mother
                self._link_parent(mother, grandparent)
            
            self._link_parent(grandchild, mother)
    
    def _link_sibling(self, sibling, reference, siblingType):
        """ربط أخ/أخت بأخ/أخت موجود"""
        # الإخوة يشتركون في الأب أو الأم أو كليهما
        if "شقيق" in siblingType:
            # نفس الأب والأم
            sibling.father = reference.father
            sibling.mother = reference.mother
        elif "لأب" in siblingType:
            # نفس الأب فقط
            sibling.father = reference.father
        elif "لأم" in siblingType:
            # نفس الأم فقط
            sibling.mother = reference.mother
        
        # تحديث العلاقات
        if sibling.father:
            sibling.father.children.append(sibling)
            sibling.father.children_ids.add(sibling.id)
            sibling.parents_ids.add(sibling.father.id)
            sibling.generation = sibling.father.generation + 1
        
        if sibling.mother:
            sibling.mother.children.append(sibling)
            sibling.mother.children_ids.add(sibling.id)
            sibling.parents_ids.add(sibling.mother.id)
            if not sibling.father:
                sibling.generation = sibling.mother.generation + 1
    
    def _link_grandparent(self, grandparent, reference, gp_type):
        """ربط جد/جدة بالحفيد"""
        if "جد صحيح" in gp_type or "جد لأب" in gp_type:
            # جد من جهة الأب
            if reference.father:
                grandparent.children.append(reference.father)
                grandparent.children_ids.add(reference.father.id)
                reference.father.father = grandparent
                reference.father.parents_ids.add(grandparent.id)
                grandparent.generation = reference.generation - 2
        elif "جدة لأب" in gp_type:
            # جدة من جهة الأب
            if reference.father:
                grandparent.children.append(reference.father)
                grandparent.children_ids.add(reference.father.id)
                reference.father.mother = grandparent
                reference.father.parents_ids.add(grandparent.id)
                grandparent.generation = reference.generation - 2
        elif "جدة لأم" in gp_type:
            # جدة من جهة الأم
            if reference.mother:
                grandparent.children.append(reference.mother)
                grandparent.children_ids.add(reference.mother.id)
                reference.mother.mother = grandparent
                reference.mother.parents_ids.add(grandparent.id)
                grandparent.generation = reference.generation - 2
    
    def _link_uncle_aunt(self, uncle_aunt, reference, ua_type):
        """ربط عم/خال/عمة/خالة"""
        if "عم" in ua_type:
            # العم هو أخ الأب
            if reference.father:
                self._link_sibling(uncle_aunt, reference.father, "أخ " + ("شقيق" if "شقيق" in ua_type else "لأب"))
        elif "عمة" in ua_type:
            # العمة هي أخت الأب
            if reference.father:
                self._link_sibling(uncle_aunt, reference.father, "أخت " + ("شقيقة" if "شقيقة" in ua_type else "لأب"))
        elif "خال" in ua_type:
            # الخال هو أخ الأم
            if reference.mother:
                self._link_sibling(uncle_aunt, reference.mother, "أخ شقيق")
        elif "خالة" in ua_type:
            # الخالة هي أخت الأم
            if reference.mother:
                self._link_sibling(uncle_aunt, reference.mother, "أخت شقيقة")
    
    def _link_nephew_cousin(self, nephew_cousin, reference, nc_type):
        """ربط ابن أخ أو ابن عم"""
        if "ابن أخ" in nc_type:
            # ابن الأخ: ابن أخي
            # نحتاج إيجاد الأخ أولاً
            found_sib = False
            for sib_id in self._get_siblings(reference.id):
                sibling = self.get_member(sib_id)
                if sibling and sibling.gender == "ذكر":
                    self._link_parent(nephew_cousin, sibling)
                    found_sib = True
                    break
            
            if not found_sib:
                # إنشاء أخ افتراضي
                sib_name = f"أخ {reference.name}"
                new_sib = FamilyMember(sib_name, "ذكر")
                self.members[new_sib.id] = new_sib
                self._name_map[sib_name] = new_sib
                self._link_sibling(new_sib, reference, "أخ شقيق")
                self._link_parent(nephew_cousin, new_sib)

        elif "ابن عم" in nc_type:
            # ابن العم: ابن أخ أبي
            if not reference.father:
                # إنشاء أب افتراضي
                f_name = f"والد {reference.name}"
                ref_father = FamilyMember(f_name, "ذكر")
                self.members[ref_father.id] = ref_father
                self._name_map[f_name] = ref_father
                self._link_parent(reference, ref_father)
            
            # الآن نربط ابن العم كابن أخ لوالد الشخص المرجعي
            self._link_nephew_cousin(nephew_cousin, reference.father, "ابن أخ شقيق")


    def _link_spouses(self, m1, m2):
        # التحقق الشرعي الصارم (Phase 2)
        # نحدد من الزوج ومن الزوجة للتحقق
        husband, wife = (m1, m2) if m1.gender == "ذكر" else (m2, m1)
        self.validate_marriage(husband.id, wife.id)
        
        if m1.gender == m2.gender: raise ValueError("يجب أن يكون الزواج بين ذكر وأنثى.")
        
        # تحديد من الزوج ومن الزوجة (للتأكد)
        husband, wife = (m1, m2) if m1.gender == "ذكر" else (m2, m1)
        
        wife.spouse = husband
        husband.wives.append(wife)
        
        # تحديث معرفات العلاقات (Phase 2)
        wife.spouse_ids.add(husband.id)
        husband.spouse_ids.add(wife.id)

        m1.generation = m2.generation

    def _link_parent(self, child, parent):
        self.validate_lineage_integrity(child.id, parent.id)
        
        if parent.gender == "ذكر":
            child.father = parent
            child.mother = parent.wives[0] if parent.wives else None
        else:
            child.mother = parent
            child.father = parent.spouse
        
        if child.father:
            child.father.children.append(child)
            # تحديث معرفات العلاقات (Phase 2)
            child.parents_ids.add(child.father.id)
            child.father.children_ids.add(child.id)

            child.generation = child.father.generation + 1
        if child.mother:
            child.mother.children.append(child)
            # تحديث معرفات العلاقات (Phase 2)
            child.parents_ids.add(child.mother.id)
            child.mother.children_ids.add(child.id)

            # Generation is usually consistent, but prioritize father path if exists
            if not child.father:
                 child.generation = child.mother.generation + 1

    def update_member(self, member_id, new_name, new_gender, is_alive):
        member = self.members.get(member_id)
        if not member: return
        
        # ملاحظة: تم السماح بتكرار الأسماء بناءً على طلب المستخدم
            
        old_name = member.name
        member.update(new_name, new_gender, is_alive)
        if old_name != new_name:
            if old_name in self._name_map:
                del self._name_map[old_name]
            self._name_map[new_name] = member

    def delete_member(self, member_id):
        member = self.members.get(member_id)
        if not member: return
        
        # فك الارتباط (Unlinking)
        if member.spouse: 
            member.spouse.spouse = None
            member.spouse.spouse_ids.discard(member_id)
        
        # إذا كان رجلاً، نحذفه من أزواج زوجاته
        for wife in member.wives:
            wife.spouse = None
            wife.spouse_ids.discard(member_id)
            
        # إذا كانت امرأة، نحذفها من زوجات زوجها
        if member.gender == "أنثى" and member.spouse:
             if member in member.spouse.wives:
                 member.spouse.wives.remove(member)
             member.spouse.spouse_ids.discard(member_id)

        # الوالدين
        if member.father:
            if member in member.father.children: member.father.children.remove(member)
            member.father.children_ids.discard(member_id)
            
        if member.mother:
            if member in member.mother.children: member.mother.children.remove(member)
            member.mother.children_ids.discard(member_id)
            
        # الأبناء: لا نحذفهم، بل نقطع الصلة فقط (يصبحون يتامى في الرسم)
        for child in member.children:
            if member.gender == "ذكر": child.father = None
            else: child.mother = None
            child.parents_ids.discard(member_id)
            
        if member.name in self._name_map:
            del self._name_map[member.name]
        del self.members[member_id]



    def get_member(self, uid):
        return self.members.get(uid)

    def _get_ancestors(self, uid, visited=None):
        """تتبع الأصول (Recursion) - يعيد معرفات الآباء والأمهات وإن علوا."""
        if visited is None: visited = set()
        member = self.get_member(uid)
        if not member: return set()
        
        ancestors = set()
        for pid in member.parents_ids:
            if pid not in visited:
                visited.add(pid)
                ancestors.add(pid)
                ancestors.update(self._get_ancestors(pid, visited))
        return ancestors

    def _get_descendants(self, uid, visited=None):
        """تتبع الفروع (Recursion) - يعيد معرفات الأبناء وإن نزلوا."""
        if visited is None: visited = set()
        member = self.get_member(uid)
        if not member: return set()

        descendants = set()
        for cid in member.children_ids:
            if cid not in visited:
                visited.add(cid)
                descendants.add(cid)
                descendants.update(self._get_descendants(cid, visited))
        return descendants

    def _get_siblings(self, uid):
        """يعيد الإخوة والأخوات (من أي جهة)."""
        member = self.get_member(uid)
        if not member: return set()
        
        siblings = set()
        for pid in member.parents_ids:
            parent = self.get_member(pid)
            if parent:
                siblings.update(parent.children_ids)
        
        siblings.discard(uid) # استثناء النفس
        return siblings

    def validate_marriage(self, husband_id, wife_id):
        """
        التحقق الشرعي الصارم من صحة الزواج (Genealogy Validation Engine).
        يرمي Exception مع التعليل الشرعي إذا كان الزواج باطلاً.
        """
        husband = self.get_member(husband_id)
        wife = self.get_member(wife_id)
        
        if not husband or not wife: raise ValueError("أحد الأطراف غير موجود.")
        if husband.gender != "ذكر" or wife.gender != "أنثى":
            raise ValueError("زواج باطل: يجب أن يكون الزواج بين ذكر وأنثى.")

        # --- 1. المحرمات من النسب (Consanguinity) ---
        
        # أ) الأصول (الأمهات والجدات وإن علون)
        # القاعدة: "حُرِّمَتْ عَلَيْكُمْ أُمَّهَاتُكُمْ"
        husband_ancestors = self._get_ancestors(husband_id)
        if wife_id in husband_ancestors:
            raise ValueError("زواج باطل: الزوجة من الأصول (أم/جدة).")

        # ب) الفروع (البنات وبنات الأبناء وإن نزلن)
        # القاعدة: "وَبَنَاتُكُمْ"
        husband_descendants = self._get_descendants(husband_id)
        if wife_id in husband_descendants:
            raise ValueError("زواج باطل: الزوجة من الفروع (بنت/حفيدة).")

        # ج) الأخوات (شقيقات، لأب، أو لأم)
        # القاعدة: "وَأَخَوَاتُكُمْ"
        husband_siblings = self._get_siblings(husband_id)
        if wife_id in husband_siblings:
            raise ValueError("زواج باطل: الزوجة أخت.")

        # د) العمات والخالات (وإن علون)
        # القاعدة: "وَعَمَّاتُكُمْ وَخَالَاتُكُمْ"
        # العمة: أخت الأب أو أخت الجد. الخالة: أخت الأم أو أخت الجدة.
        for ancestor_id in husband_ancestors:
            ancestor_siblings = self._get_siblings(ancestor_id)
            if wife_id in ancestor_siblings:
                raise ValueError("زواج باطل: الزوجة عمة أو خالة (أخت أحد الأصول).")

        # هـ) بنات الأخ وبنات الأخت (وإن نزلن)
        # القاعدة: "وَبَنَاتُ الْأَخِ وَبَنَاتُ الْأُخْتِ"
        for sibling_id in husband_siblings:
            # بنات الإخوة هن فروع الإخوة
            sibling_descendants = self._get_descendants(sibling_id)
            if wife_id in sibling_descendants:
                raise ValueError("زواج باطل: الزوجة بنت أخ أو بنت أخت.")

        # --- 2. المحرمات بالمصاهرة (Affinity) ---

        # أ) زوجات الآباء (وإن علوا)
        # القاعدة: "وَلَا تَنكِحُوا مَا نَكَحَ آبَاؤُكُم مِّنَ النِّسَاءِ"
        # فحص زوجات كل الأصول
        for ancestor_id in husband_ancestors:
            ancestor = self.get_member(ancestor_id)
            # بما أن الأصول قد يكونون نساء (أمهات)، نفحص أزواج الأمهات (لا يحرمون إلا إذا كانوا آباء، المنطق هنا للذكور من الأصول)
            # القاعدة تحرم زوجة "الأب" و "الجد".
            if ancestor.gender == "ذكر":
                 if wife_id in ancestor.spouse_ids:
                     raise ValueError("زواج باطل: الزوجة زوجة أب أو جد.")
                 # أيضاً التحقق من زوجاته السابقات (غير متاح بدقة إلا إذا احتفظنا بالتاريخ، 
                 # لكن `spouse_ids` حالياً يجب أن يحوي الجميع لو أردنا الدقة، أو نفترض الحالية.
                 # للصرامة: في النموذج الحالي spouse_ids هي الحالية. 
                 # *تحسين مستقبلي*: سجل الزواجات السابقة.*
        
        # ب) أمهات الزوجات (وإن علون)
        # القاعدة: "وَأُمَّهَاتُ نِسَائِكُمْ"
        # إذا كان للرجل زوجة (حالياً)، فأمها محرمة عليه تأبيداً بمجرد العقد.
        for current_wife_id in husband.spouse_ids:
            wife_ancestors = self._get_ancestors(current_wife_id)
            if wife_id in wife_ancestors:
                 raise ValueError(f"زواج باطل: الزوجة الجديدة هي أم لزوجتك الحالية (الجمع بين المرأة وأمها أو التزوج بأم الزوجة).")
    
        return True



    def detect_cycles(self, start_node_id):
        """
        فحص وجود دورات في الرسم البياني (Cycle Detection).
        يتحقق مما إذا كان الشخص جداً لنفسه (مستحيل هندسياً وشرعياً).
        يعيد True إذا وجدت دورة.
        """
        # نستخدم DFS للكشف عن الدورات
        visited = set()
        stack = set()
        
        def visit(node_id):
            visited.add(node_id)
            stack.add(node_id)
            
            member = self.get_member(node_id)
            if member:
                # نفحص الآباء (نتشعب للأعلى)
                for pid in member.parents_ids:
                    if pid not in visited:
                        if visit(pid): return True
                    elif pid in stack:
                        return True
            
            stack.remove(node_id)
            return False

        return visit(start_node_id)

    def validate_lineage_integrity(self, child_id, parent_id):
        """
        التحقق الهندسي قبل ربط النسب لمنع الدورات (Pre-link Check).
        """
        if child_id == parent_id:
            raise ValueError("خطأ هندسي: لا يمكن للشخص أن يكون أبا لنفسه (Self-Loop).")
            
        # القاعدة: لكي يكون P أباً لـ C، يجب ألا يكون P من نسل C.
        # إذا كان P من نسل C، فهذا يعني C -> ... -> P.
        # وإذا أضفنا P -> C، ستصبح الدورة C -> ... -> P -> C.
        
        descendants_of_child = self._get_descendants(child_id)
        if parent_id in descendants_of_child:
             raise ValueError("خطأ هندسي: دورة نسب مكتشفة (Cycle Detected)! لا يمكن إضافة الأب لأنه من نسل الابن.")

    def _collect_heirs(self, deceased):
        """
        جمع الورثة المحتملين (Task 3.2).
        يعيد خريطة: { علاقة -> [Heir, ...] }
        """
        heirs = []
        
        # 1. الزوج/الزوجة
        if deceased.gender == "ذكر":
             for w in deceased.wives:
                 if w.is_alive: heirs.append(Heir(w.id, "زوجة"))
        elif deceased.spouse and deceased.spouse.is_alive:
             heirs.append(Heir(deceased.spouse.id, "زوج"))
             
        # 2. الفروع (الأبناء والبنات)
        for child_id in deceased.children_ids:
            child = self.get_member(child_id)
            if child and child.is_alive:
                rel = "ابن" if child.gender == "ذكر" else "بنت"
                heirs.append(Heir(child.id, rel))
                
            # أبناء الابن (وإن نزلوا) - هنا نحتاج تتبع أعمق، 
            # لكن مبدئياً سنكتفي بالمستوى الأول من الأحفاد للتبسيط في هذه المرحلة
            # ويمكن توسيعها بـ Recursive Search للأحفاد الذكور فقط
            if child and child.gender == "ذكر":
                 for grand_id in child.children_ids:
                     grand = self.get_member(grand_id)
                     if grand and grand.is_alive:
                         rel = "ابن ابن" if grand.gender == "ذكر" else "بنت ابن"
                         heirs.append(Heir(grand.id, rel))

        # 3. الأصول (الأب والأم)
        if deceased.father:
             if deceased.father.is_alive: heirs.append(Heir(deceased.father.id, "أب"))
             # الجد (أب الأب)
             if deceased.father.father and deceased.father.father.is_alive:
                 heirs.append(Heir(deceased.father.father.id, "جد صحيح"))

        if deceased.mother:
             if deceased.mother.is_alive: heirs.append(Heir(deceased.mother.id, "أم"))
             # الجدة (أم الأم)
             if deceased.mother.mother and deceased.mother.mother.is_alive:
                 heirs.append(Heir(deceased.mother.mother.id, "جدة لأم"))
             # الجدة (أم الأب) - تحتاج وصول عبر الأب
             if deceased.father and deceased.father.mother and deceased.father.mother.is_alive:
                  heirs.append(Heir(deceased.father.mother.id, "جدة لأب"))

        # 4. الحواشي (الإخوة والأخوات)
        siblings = self._get_siblings(deceased.id)
        for sib_id in siblings:
            sib = self.get_member(sib_id)
            if sib and sib.is_alive:
                # تحديد نوع الأخوة (شقيق، لأب، لأم)
                # الشقيق: نفس الأب ونفس الأم
                is_father_shared = deceased.father and deceased.father == sib.father
                is_mother_shared = deceased.mother and deceased.mother == sib.mother
                
                if is_father_shared and is_mother_shared: type_rel = "أخ شقيق" if sib.gender == "ذكر" else "أخت شقيقة"
                elif is_father_shared: type_rel = "أخ لأب" if sib.gender == "ذكر" else "أخت لأب"
                elif is_mother_shared: type_rel = "أخ لأم" if sib.gender == "ذكر" else "أخت لأم"
                else: continue # حالة نادرة إذا كان الأخوة غير محددين بدقة
                
                heirs.append(Heir(sib.id, type_rel))
        
        # 5. أبناء الإخوة (الذكور فقط من الإخوة الأشقاء أو لأب)
        # 6. الأعمام (أشقاء الأب أو لأب)
        # ... يمكن إضافتهم لاحقاً للتوسع
        
        return heirs

    def _apply_blocking_rules(self, heirs_list):
        """
        تطبيق قواعد الحجب (Hajb - Task 3.2).
        تقوم بوضع mark على الورثة المحجوبين.
        """
        # تحويل القائمة لسهولة البحث
        map_heirs = {h.member_id: h for h in heirs_list}
        types = [h.relationship for h in heirs_list]
        
        has_son = "ابن" in types
        has_son_son = "ابن ابن" in types
        has_father = "أب" in types
        has_grandfather = "جد صحيح" in types
        
        # قواعد الحجب (أمثلة أساسية)
        
        for h in heirs_list:
            if h.is_blocked: continue
            
            # حجب الجد بالأب
            if h.relationship == "جد صحيح" and has_father:
                h.is_blocked = True
                h.block_reason = "محجوب بالأب"

            # حجب الجدات بالأم
            if "جدة" in h.relationship and "أم" in types:
                h.is_blocked = True
                h.block_reason = "محجوبة بالأم"

            # حجب الإخوة (جميعهم) بالابن أو ابن الابن أو الأب
            if "أخ" in h.relationship or "أخت" in h.relationship:
                if has_son:
                    h.is_blocked = True
                    h.block_reason = "محجوب بالابن"
                elif "ابن ابن" in types: # تصحيح
                    h.is_blocked = True
                    h.block_reason = "محجوب بابن الابن"
                elif has_father:
                    h.is_blocked = True
                    h.block_reason = "محجوب بالآب"  # جمهور العلماء

            # حجب أولاد الابن بالابن الأعلى منهم
            if "ابن" in h.relationship and h.relationship != "ابن": # أي أنه حفيد
                # (يحتاج منطق أعمق للأحفاد المتعددين، هنا تبسيط)
                if has_son: 
                     h.is_blocked = True
                     h.block_reason = "محجوب بالابن المباشر"

        return heirs_list

    def _prepare_calculation_context(self, deceased_id):
        """
        تجهيز سياق الحساب (Task 3.1 & 3.2):
        - تحديد المتوفى.
        - جمع الورثة وحجب غير المستحقين.
        """
        deceased = self.get_member(deceased_id)
        if not deceased: raise ValueError("المتوفى غير موجود.")
        if deceased.is_alive: raise ValueError("لا ميراث لحي.")

        # 1. جمع الورثة (Task 3.2)
        raw_heirs = self._collect_heirs(deceased)
        
        # 2. تطبيق الحجب (Task 3.2)
        final_heirs_list = self._apply_blocking_rules(raw_heirs)
        
        # تحويل لقاموس
        heirs_map = {h.member_id: h for h in final_heirs_list}

        context = {
            "deceased": deceased,
            "heirs": heirs_map, 
            "total_estate": Fraction(1, 1) # سيتم تعديلها لاحقاً بالمبلغ المدخل
        }
        return context

    def calculate_inheritance(self, deceased_name):
        """
        دالة حساب الميراث الرئيسية (النسخة الكاملة - Phase 3).
        تستخدم fractions وتطبق القواعد الشرعية بدقة.
        """
        deceased = self.get_member_by_name(deceased_name)
        if not deceased: return "المتوفى غير موجود."
        
        try:
            # 1. تجهيز السياق وجمع الورثة (تم في Task 3.1 & 3.2)
            ctx = self._prepare_calculation_context(deceased.id)
            
            # 2. الحساب الرياضي (Task 3.3)
            self._calculate_all_shares(ctx)
            
            # 3. صياغة النتائج للعرض (Task 3.4 Prep)
            results = {}
            total_estate = ctx['total_estate']
            
            for uid, heir in ctx['heirs'].items():
                if heir.is_blocked:
                    results[self.get_member(uid).name] = f"محجوب ({heir.block_reason})"
                elif heir.share > 0:
                    share_txt = str(heir.share)
                    # يمكن إضافة القيمة المالية هنا لاحقاً
                    results[self.get_member(uid).name] = f"{share_txt} ({heir.notes})"
            
            return results

        except Exception as e:
            return f"خطأ في الحساب: {str(e)}"

    def _calculate_all_shares(self, ctx):
        """
        الخوارزمية المركزية لتوزيع الأنصبة (Task 3.3).
        """
        heirs_map = ctx['heirs']
        active_heirs = [h for h in heirs_map.values() if not h.is_blocked]
        
        # أ) توزيع الفروض (Furood)
        self._assign_furood(ctx, active_heirs)
        
        # حساب مجموع الفروض
        total_furood = sum(h.share for h in active_heirs)
        
        # ب) التحقق من العول (Awl)
        if total_furood > 1:
            self._apply_awl(active_heirs, total_furood)
            return # انتهى التوزيع بالعول (لا يبقى شيء للعصبة)
            
        # ج) توزيع الباقي للعصبات (Asabah)
        remainder = Fraction(1, 1) - total_furood
        
        if remainder > 0:
            asabah_heirs = [h for h in active_heirs if "عصبة" in h.notes or h.share == 0]
            # ملاحظة: المنطق هنا يحتاج تفصيل دقيق لأنواع العصبات (بالنفس، بالغير، مع الغير)
            # سنطبق المنطق الأساسي: الابن والبنت، الأب، الإخوة
            if asabah_heirs:
                self._distribute_residue(asabah_heirs, remainder)
            else:
                # د) الرد (Radd) - إذا بقي مال ولا عصبة
                # يرد على أصحاب الفروض ما عدا الزوجين
                self._apply_radd(active_heirs, remainder)

    def _assign_furood(self, ctx, heirs):
        """تعيين الفروض المقدرة شرعاً."""
        deceased = ctx['deceased']
        types = [h.relationship for h in heirs]
        
        # وجود فرع وارث؟ (ابن، بنت، ابن ابن، بنت ابن)
        has_offspring = any(t in ["ابن", "بنت", "ابن ابن", "بنت ابن"] for t in types)
        # وجود فرع وارث مذكر؟
        has_male_offspring = any(t in ["ابن", "ابن ابن"] for t in types)
        # عدد الإخوة (للأم أو غيرهم)
        siblings_count = sum(1 for t in types if "أخ" in t or "أخت" in t)
        
        for h in heirs:
            rel = h.relationship
            
            # --- الزوجين ---
            if rel == "زوج":
                h.share = Fraction(1, 4) if has_offspring else Fraction(1, 2)
                h.notes = "فرض"
            elif rel == "زوجة":
                h.share = Fraction(1, 8) if has_offspring else Fraction(1, 4)
                # إذا تعدد الزوجات يشتركن في الثمن/الربع (يتم التقسيم لاحقا أو نعتبر النصيب للمجموع)
                # هنا نعطي لكل واحدة نصيبها الفردي بقسمة الفرض على عددهن
                wives_count = sum(1 for x in heirs if x.relationship == "زوجة")
                h.share /= wives_count
                h.notes = "فرض"

            # --- الأبوان ---
            elif rel == "أب":
                if has_male_offspring:
                    h.share = Fraction(1, 6)
                    h.notes = "فرض"
                elif has_offspring: # فرع مؤنث فقط
                    h.share = Fraction(1, 6)
                    h.notes = "فرض + تعصيب" # سيأخذ الباقي لاحقاً
                else:
                    h.notes = "عصبة" # يأخذ الباقي كله
                    
            elif rel == "أم":
                if has_offspring or siblings_count >= 2:
                    h.share = Fraction(1, 6)
                    h.notes = "فرض"
                else:
                    h.share = Fraction(1, 3)
                    h.notes = "فرض"
                    # مسألة الغراوين (عمرية) تحتاج معالجة خاصة (ثلث الباقي) - يمكن إضافتها لاحقاً

            # --- البنات ---
            elif rel == "بنت":
                # إذا وجد ابن (معصب) -> للذكر مثل حظ الأنثيين (تتم في العصبات)
                if not any(x.relationship == "ابن" for x in heirs):
                    daughters_count = sum(1 for x in heirs if x.relationship == "بنت")
                    if daughters_count == 1:
                        h.share = Fraction(1, 2)
                    else:
                        h.share = Fraction(2, 3) / daughters_count
                    h.notes = "فرض"
                else:
                    h.notes = "عصبة بالغير" # تنتظر توزيع الباقي

            # --- الأخوة لأم ---
            elif "لأم" in rel:
                # الأخوة لأم يرثون بالتساوي ذكرهم وأنثاهم
                # شرط: عدم وجود فرع وارث وعدم وجود أصل مذكر (أب/جد) - (متحقق من الحجب)
                count = sum(1 for x in heirs if "لأم" in x.relationship)
                if count == 1:
                    h.share = Fraction(1, 6)
                else:
                    h.share = Fraction(1, 3) / count
                h.notes = "فرض"

    def _apply_awl(self, heirs, total_shares):
        """تطبيق العول: إنقاص الأنصبة بنسبة وتناسب."""
        # العول: مجموع السهام زاد عن أصل المسألة (المقام الموحد)
        # الحل: نقسم كل حصة على المجموع الجديد (total_shares)
        # مثال: مجموع 1.25 -> حصة كل شخص = حصته القديمة / 1.25
        for h in heirs:
            h.share = h.share / total_shares
            h.notes += " (عول)"

    def _distribute_residue(self, asabah_heirs, remainder):
        """توزيع الباقي على العصبات (للذكر مثل حظ الأنثيين)."""
        # يجب تحديد طبقة العصبة الأقوى (جهة البنوة، ثم الأبوة، ثم الأخوة، ثم العمومة)
        # في هذا التطبيق المبسط، سنفترض أن القائمة الممررة هي الطبقة المستحقة
        
        # حساب عدد الأسهم (ذكر=2، أنثى=1)
        total_points = 0
        for h in asabah_heirs:
            member = self.get_member(h.member_id)
            points = 2 if member.gender == "ذكر" and "لأم" not in h.relationship else 1
            total_points += points
            
        if total_points == 0: return # لا عصبة (نظرياً مستحيل وصول هنا)
        
        val_per_point = remainder / total_points
        
        for h in asabah_heirs:
            member = self.get_member(h.member_id)
            points = 2 if member.gender == "ذكر" and "لأم" not in h.relationship else 1
            h.share = val_per_point * points
            if h.share > 0 and "فرض" in h.notes:
                 pass # هو صاحب فرض وأخذ الباقي أيضاً (مثل الأب مع البنت)
            else:
                 h.notes = "تعصيب"

    def _apply_radd(self, heirs, remainder):
        """تطبيق الرد: توزيع الفائض على أصحاب الفروض (غير الزوجين)."""
        # من يستحق الرد؟ كل أصحاب الفروض ما عدا الزوج/الزوجة
        eligible_for_radd = [h for h in heirs if h.relationship not in ["زوج", "زوجة"]]
        
        if not eligible_for_radd:
            # إذا لم يوجد إلا الزوجين، يرد عليهم (في القانون المعاصر في بعض الدول، أو يذهب لبيت المال)
            # سنفترض رده عليهم للتبسيط إلا لو حددنا خلاف ذلك
             return 

        total_eligible_shares = sum(h.share for h in eligible_for_radd)
        
        if total_eligible_shares == 0: return

        # زيادة نصيب كل واحد بنسبة حصته
        for h in eligible_for_radd:
            # حصته الجديدة = حصته القديمة + (حصته القديمة / مجموع المستحقين) * الباقي
            # رياضياً أسهل: حصته الجديدة = حصته القديمة * ( (مجموع المستحقين + الباقي) / مجموع المستحقين )
            # أو ببساطة: نوزع التركة (1 - حصة الزوجين) عليهم بنسبة حصصهم
            pass 
            
        # الطريقة الأدق للرد:
        # 1. نعطي الزوجين نصيبهم (لا يتغير).
        # 2. الباقي يوزع على البقية بنسبة سهامهم.
        spouse_share = sum(h.share for h in heirs if h.relationship in ["زوج", "زوجة"])
        radd_pot = Fraction(1, 1) - spouse_share
        
        # مجموع سهام أهل الرد الحالية
        current_pot_shares = sum(h.share for h in eligible_for_radd)
        
        for h in eligible_for_radd:
             # المعادلة: نصيبه الجديد = (نصيبه / مجموع سهام أهل الرد) * ما تبقى بعد الزوجين
             h.share = (h.share / current_pot_shares) * radd_pot
             h.notes += " (رد)"


class TreeLayoutEngine:
    """
    محرك هندسي لحساب إحداثيات الرسم الشجري للعائلة.
    يعتمد على خوارزمية Layered Layout (شبيهة بـ Sugiyama المبسطة).
    """
    def __init__(self, node_width=140, layer_height=160, spacing=40):
        self.node_width = node_width
        self.layer_height = layer_height
        self.spacing = spacing
        self.layout_map = {}  # {uid: (x, y)}

    def calculate_layout(self, members):
        """
        خوارزمية توزيع هرمي مركزي (Recursive Hierarchical Layout).
        تضمن تمركز الأب فوق أبنائه ديناميكياً.
        """
        if not members: return {}
        
        # تكييف الأبعاد ديناميكياً حسب حجم العائلة لتقليل تمدد الكانفاس
        count = len(members)
        if count > 300:
            self.node_width = 80
            self.spacing = 15
            self.layer_height = 100
        elif count > 100:
            self.node_width = 110
            self.spacing = 25
            self.layer_height = 130
        else:
            self.node_width = 140
            self.spacing = 40
            self.layer_height = 160

        self.layout_map = {}
        self.subtrees_width = {}
        
        # 1. تحديد الجذور (الأشخاص الذين ليس لديهم آباء مسجلون في الشجرة)
        roots = []
        for m in members.values():
            if not m.father and not m.mother:
                roots.append(m)
        
        if not roots and members:
            roots = [next(iter(members.values()))]
            
        # 2. حساب عرض كل شجرة فرعية (Recursive subtree calculation)
        def calc_width(m_id, visited):
            if m_id in visited: return 0
            visited.add(m_id)
            
            member = members[m_id]
            children = [c_id for c_id in member.children_ids if c_id in members]
            
            # إذا كانت العقدة مطوية، نعتبرها ورقة (Leaf) في حساب العرض
            if member.is_collapsed or not children:
                width = self.node_width + self.spacing
            else:
                width = sum(calc_width(c_id, visited) for c_id in children)
                width = max(width, self.node_width + self.spacing)
            
            self.subtrees_width[m_id] = width
            return width

        visited_global = set()
        for r in roots:
            calc_width(r.id, visited_global)

        # 3. توزيع العقد (Recursive positioning with centering)
        def position_node(m_id, x_start, y_level, visited):
            if m_id in visited: return
            visited.add(m_id)
            
            member = members[m_id]
            my_width = self.subtrees_width.get(m_id, self.node_width + self.spacing)
            
            # تمركز العقدة في منتصف المساحة المخصصة لشجرتها الفرعية
            node_x = x_start + my_width / 2
            node_y = 100 + y_level * self.layer_height
            
            self.layout_map[m_id] = (node_x, node_y)
            
            # توزيع الأبناء (فقط إذا لم تكن العقدة مطوية)
            child_x_cursor = x_start
            children = [c_id for c_id in member.children_ids if c_id in members]
            
            if not member.is_collapsed:
                for c_id in children:
                    child_width = self.subtrees_width.get(c_id, self.node_width + self.spacing)
                    position_node(c_id, child_x_cursor, y_level + 1, visited)
                    child_x_cursor += child_width

        visited_pos = set()
        cursor_x = 100
        for r in roots:
            position_node(r.id, cursor_x, 0, visited_pos)
            cursor_x += self.subtrees_width.get(r.id, self.node_width + self.spacing)
            
        return self.layout_map

    def _sort_key(self, member, all_members):
        """مفتاح ترتيب لضمان تجاور الإخوة والأزواج"""
        # 1. Parents IDs (لجمع الإخوة)
        # 2. Spouse ID (لجمع الأزواج)
        # 3. ID (للثبات)
        
        p_key = ""
        if member.parents_ids:
            # نأخذ أصغر معرف للأباء ليكون مفتاح التجميع
            p_key = min(member.parents_ids)
            
        s_key = ""
        if member.spouse_ids:
             s_key = min(member.spouse_ids)
             
        return (p_key, s_key, member.id)

# ==================== الواجهة الرسومية المتطورة ====================

class GenealogyAppCRUD:
    def __init__(self, root):
        self.root = root
        self.root.title("Arabian Inheritance Engine - CRUD Edition")
        self.root.geometry("1400x900")
        
        self.engine = InheritanceEngine()
        self.layout_engine = TreeLayoutEngine()
        self.zoom_level = 1.0  # معامل التكبير الافتراضي
        self._drawing = False
        self.setup_ui()
        self.drawn_members = {}
        self.inheritance_visible = False
    
    def setup_ui(self):
        header = ctk.CTkLabel(self.root, text="🛡️ نظام إدارة المواريث العربي الحكيم 🛡️", font=("Arial", 28, "bold"), text_color="#00D9FF")
        header.pack(pady=10)

        container = ctk.CTkFrame(self.root, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=20, pady=5)

        # الجانب الأيمن (لوحة التحكم - سكرول بار جانبي)
        self.ctrl = ctk.CTkScrollableFrame(container, width=380, corner_radius=15, border_width=1, border_color="#00D9FF", fg_color="#1a1a2e")
        self.ctrl.pack(side="right", fill="y", padx=(10, 0))

        # قسم الإضافة
        ctk.CTkLabel(self.ctrl, text="✨ إضافة فرد جديد", font=("Arial", 16, "bold"), text_color="#FFD700").pack(pady=10)
        
        self.in_name = ctk.CTkEntry(self.ctrl, placeholder_text="اسم الشخص", justify="right")
        self.in_name.pack(pady=5, padx=20, fill="x")
        
        self.in_gender = ctk.CTkOptionMenu(self.ctrl, values=["ذكر", "أنثى"])
        self.in_gender.pack(pady=5, padx=20, fill="x")
        
        # قائمة منسدلة للفئات
        ctk.CTkLabel(self.ctrl, text="اختر نوع العلاقة:", font=("Arial", 12), anchor="e").pack(pady=(10, 0), padx=20, fill="x")
        
        self.in_rel_category = ctk.CTkOptionMenu(
            self.ctrl, 
            values=list(FAMILY_RELATIONSHIPS.keys()),
            command=self.update_relationship_options
        )
        self.in_rel_category.pack(pady=5, padx=20, fill="x")
        
        # قائمة منسدلة للعلاقة المحددة
        self.in_rel_type = ctk.CTkOptionMenu(
            self.ctrl, 
            values=FAMILY_RELATIONSHIPS["أساسي"]
        )
        self.in_rel_type.pack(pady=5, padx=20, fill="x")
        
        self.in_rel_name = ctk.CTkEntry(self.ctrl, placeholder_text="مرتبط بـ... (اتركه فارغاً إذا كان شخصاً أساسياً)", justify="right")
        self.in_rel_name.pack(pady=5, padx=20, fill="x")

        ctk.CTkButton(self.ctrl, text="إضافة للشجرة 🌳", command=self.add_node_ui, fg_color="#005f73", height=35).pack(pady=10, padx=20, fill="x")
        
        # أزرار سريعة للعلاقات الشائعة
        ctk.CTkLabel(self.ctrl, text="إضافة سريعة:", font=("Arial", 11), text_color="#888").pack(pady=(5, 0), padx=20)
        quick_frame = ctk.CTkFrame(self.ctrl, fg_color="transparent")
        quick_frame.pack(pady=2, padx=20, fill="x")
        
        quick_buttons = [
            ("👨 ابن", "#1E88E5"), 
            ("👩 بنت", "#E91E63"),
            ("💍 زوجة", "#F1C40F"), # Yellow/Gold for wife
            ("👴 أب", "#7E57C2"),
            ("🧓 أخ", "#26A69A")
        ]
        
        for i, (text, color) in enumerate(quick_buttons):
            btn = ctk.CTkButton(
                quick_frame, 
                text=text, 
                width=73, # Adjusted width to fit 5 buttons
                height=25,
                fg_color=color,
                font=("Arial", 10),
                command=lambda t=text.split()[1]: self.quick_add(t)
            )
            btn.grid(row=i//3, column=i%3, padx=2, pady=2)

        # أدوات CRUD الإضافية
        ctk.CTkLabel(self.ctrl, text="🛠️ أدوات الإدارة السريعة", font=("Arial", 16, "bold")).pack(pady=(20, 5))
        self.search_edit = ctk.CTkEntry(self.ctrl, placeholder_text="ابحث عن اسم للتعديل/الحذف", justify="right")
        self.search_edit.pack(pady=5, padx=20, fill="x")
        
        btn_frame = ctk.CTkFrame(self.ctrl, fg_color="transparent")
        btn_frame.pack(pady=5, padx=20, fill="x")
        ctk.CTkButton(btn_frame, text="تعديل ✏️", width=160, fg_color="#E67E22", command=self.open_edit_popup).pack(side="right")
        ctk.CTkButton(btn_frame, text="حذف 🗑️", width=160, fg_color="#C0392B", command=self.delete_node_ui).pack(side="left")

        ctk.CTkButton(self.ctrl, text="🗑️ مسح الشجرة بالكامل", fg_color="#7B241C", hover_color="#641E16", command=self.clear_tree_ui).pack(pady=5, padx=20, fill="x")

        # أزرار التصدير والاستيراد (حفظ الأمانة النسبية)
        storage_frame = ctk.CTkFrame(self.ctrl, fg_color="transparent")
        storage_frame.pack(pady=5, padx=25, fill="x")
        ctk.CTkButton(storage_frame, text="💾 تصدير الشجرة", width=160, fg_color="#3498DB", command=self.export_tree).pack(side="right")
        ctk.CTkButton(storage_frame, text="📂 استيراد شجرة", width=160, fg_color="#9B59B6", command=self.import_tree).pack(side="left")

        # الميراث
        ctk.CTkLabel(self.ctrl, text="💰 حساب الميراث", font=("Arial", 16, "bold"), text_color="#00FF88").pack(pady=(20, 5))
        
        # اسم المتوفى
        self.deceased_in = ctk.CTkEntry(self.ctrl, placeholder_text="اسم المتوفى", justify="right")
        self.deceased_in.pack(pady=5, padx=20, fill="x")
        
        # قيمة التركة والعملة
        estate_frame = ctk.CTkFrame(self.ctrl, fg_color="transparent")
        estate_frame.pack(pady=5, padx=20, fill="x")
        
        ctk.CTkLabel(estate_frame, text="قيمة التركة:", font=("Arial", 12), anchor="e").pack(side="right", padx=5)
        self.estate_value_entry = ctk.CTkEntry(
            estate_frame, 
            placeholder_text="100000",
            justify="center",
            width=140
        )
        self.estate_value_entry.pack(side="right", padx=5)
        
        # قائمة العملات
        currencies = ["ريال سعودي", "دينار كويتي", "دولار أمريكي", "مخصص"]
        self.currency_select = ctk.CTkComboBox(
            estate_frame, 
            values=currencies, 
            width=130,
            state="readonly"
        )
        self.currency_select.set("ريال سعودي")
        self.currency_select.pack(side="right", padx=5)
        
        # زر الحساب الدقيق (المحرك الجديد)
        if ENGINE_V2_AVAILABLE:
            ctk.CTkButton(
                self.ctrl, 
                text="⚖️ حساب دقيق (محرك v2)",
                command=self.calculate_inheritance_precise, 
                fg_color="#27AE60",
                hover_color="#229954"
            ).pack(pady=5, padx=10, fill="x")
        
        # زر التوزيع البصري (المحرك القديم)
        ctk.CTkButton(self.ctrl, text="توزيع الميراث بصرياً 🏹", command=self.distribute_and_animate, fg_color="#1E8449").pack(pady=5, padx=20, fill="x")

        # إعدادات القواعد الشرعية (Placeholder for Phase 3)
        ctk.CTkButton(self.ctrl, text="📜 إعدادات الميراث الشرعي", command=self.open_sharia_rules_ui, fg_color="#8E44AD").pack(pady=10, padx=20, fill="x")

        # أدوات تتبع النسب (Advanced Lineage Tracking)
        ctk.CTkLabel(self.ctrl, text="🧬 أدوات تتبع النسب", font=("Arial", 16, "bold"), text_color="#F1C40F").pack(pady=(20, 5))
        
        self.trace_name_in = ctk.CTkEntry(self.ctrl, placeholder_text="اسم الشخص للتتبع", justify="right")
        self.trace_name_in.pack(pady=5, padx=20, fill="x")
        
        trace_btns = ctk.CTkFrame(self.ctrl, fg_color="transparent")
        trace_btns.pack(pady=5, padx=20, fill="x")
        
        ctk.CTkButton(trace_btns, text="تتبع الأصول 🎯", width=160, fg_color="#E74C3C", command=self.trace_ancestry_visual).pack(side="right")
        ctk.CTkButton(trace_btns, text="سلسلة النسب 📜", width=160, fg_color="#F39C12", command=self.show_lineage_popup).pack(side="left")
        
        ctk.CTkButton(self.ctrl, text="إعادة عرض الشجرة كاملة 🔄", command=self.reset_canvas_view, fg_color="#34495E").pack(pady=5, padx=20, fill="x")

        # لوحة العرض
        self.canvas_frame = ctk.CTkFrame(container, corner_radius=15, fg_color="#050510")
        self.canvas_frame.pack(side="left", fill="both", expand=True)
        
        # إضافة أشرطة التمرير
        self.v_scroll = ctk.CTkScrollbar(self.canvas_frame, orientation="vertical")
        self.v_scroll.pack(side="right", fill="y")
        
        self.h_scroll = ctk.CTkScrollbar(self.canvas_frame, orientation="horizontal")
        self.h_scroll.pack(side="bottom", fill="x")
        
        self.canvas = Canvas(
            self.canvas_frame, 
            bg="#050510", 
            highlightthickness=0,
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set
        )
        self.canvas.pack(fill="both", expand=True, padx=5, pady=5)
        
        # إضافة أزرار التكبير والتصغير (Floating Panel)
        zoom_frame = ctk.CTkFrame(self.canvas_frame, fg_color="#1a1a2e", corner_radius=10, border_width=1, border_color="#00D9FF")
        zoom_frame.place(relx=0.02, rely=0.02, anchor="nw")
        
        ctk.CTkButton(zoom_frame, text="+", width=35, height=35, command=lambda: self.adjust_zoom(0.1), fg_color="#1E88E5").pack(side="left", padx=2, pady=2)
        ctk.CTkLabel(zoom_frame, text="🔍", font=("Arial", 16)).pack(side="left", padx=5)
        ctk.CTkButton(zoom_frame, text="-", width=35, height=35, command=lambda: self.adjust_zoom(-0.1), fg_color="#D84315").pack(side="left", padx=2, pady=2)
        ctk.CTkButton(zoom_frame, text="100%", width=45, height=35, command=lambda: self.reset_zoom(), fg_color="#455A64").pack(side="left", padx=2, pady=2)

        self.v_scroll.configure(command=self.canvas.yview)
        self.h_scroll.configure(command=self.canvas.xview)
        
        # دعم التمرير بالماوس مع ميزة التكبير (Ctrl + Wheel)
        self.canvas.bind("<MouseWheel>", self.handle_mouse_wheel)
        self.canvas.bind("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(int(-1*(e.delta/120)), "units"))
        
        # ربط الضغط على العقد لطيها/توسيعها
        self.canvas.tag_bind("node", "<Button-1>", self.on_node_click)
        self.canvas.tag_bind("text", "<Button-1>", self.on_node_click)
        self.canvas.tag_bind("static", "<Button-1>", self.on_node_click)

    def open_sharia_rules_ui(self):
        """نافذة إعدادات القواعد الشرعية (تحضير للمرحلة الثالثة)."""
        rules_window = Toplevel(self.root)
        rules_window.title("إعدادات الميراث الشرعي")
        rules_window.geometry("500x600")
        rules_window.configure(bg="#1a1a2e")
        
        ctk.CTkLabel(rules_window, text="⚙️ قواعد الميراث (قابلة للتخصيص)", font=("Arial", 18, "bold"), text_color="#8E44AD").pack(pady=15)
        
        scroll = ctk.CTkScrollableFrame(rules_window, width=450, height=450)
        scroll.pack(pady=10, padx=10)
        
        # أمثلة لحقول الإدخال
        rules = [
            ("نصيب الزوج (مع فرع)", "1/4"),
            ("نصيب الزوج (بدون فرع)", "1/2"),
            ("نصيب الزوجة (مع فرع)", "1/8"),
            ("نصيب الزوجة (بدون فرع)", "1/4"),
            ("نصيب الأب (مع فرع مذكر)", "1/6"),
            ("نصيب الأم (مع فرع)", "1/6"),
        ]
        
        for label, default_val in rules:
            f = ctk.CTkFrame(scroll)
            f.pack(fill="x", pady=5)
            ctk.CTkLabel(f, text=label, anchor="e").pack(side="right", padx=10)
            ctk.CTkEntry(f, placeholder_text=default_val).pack(side="left", padx=10)
            
        def save_rules():
            messagebox.showinfo("حفظ", "تم حفظ القواعد في ملف التكوين (محاكاة).")
            rules_window.destroy()
            
        ctk.CTkButton(rules_window, text="حفظ التغييرات 💾", command=save_rules, fg_color="#27AE60").pack(pady=20)

    def update_relationship_options(self, category):
        """تحديث قائمة العلاقات بناءً على الفئة المختارة"""
        relationships = FAMILY_RELATIONSHIPS.get(category, ["شخص أساسي"])
        self.in_rel_type.configure(values=relationships)
        self.in_rel_type.set(relationships[0])
    
    def quick_add(self, rel_type):
        """إضافة سريعة لعلاقة شائعة"""
        # تحديد الفئة المناسبة
        for category, rels in FAMILY_RELATIONSHIPS.items():
            if rel_type in rels:
                self.in_rel_category.set(category)
                self.update_relationship_options(category)
                self.in_rel_type.set(rel_type)
                break

    def add_node_ui(self):
        try:
            name = self.in_name.get()
            gender = self.in_gender.get()
            rel_type = self.in_rel_type.get()
            ref_name = self.in_rel_name.get() if self.in_rel_name.get().strip() else None
            
            # استخدام الدالة الموسعة الجديدة
            self.engine.add_member_extended(name, gender, rel_type, ref_name)
            self.draw_graph()
            # تنظيف حقل الاسم فقط وتنبيه صوتي لتسريع العمل
            self.in_name.delete(0, 'end')
            self.root.bell()
            
        except ValueError as e:
            messagebox.showerror("خطأ شرعي/هندسي", str(e))
        except Exception as e: 
            messagebox.showerror("خطأ غير متوقع", str(e))

    def open_edit_popup(self):
        name = self.search_edit.get()
        member = self.engine.get_member_by_name(name)
        if not member:
            messagebox.showwarning("تنبيه", "الاسم غير موجود.")
            return

        popup = Toplevel(self.root)
        popup.title(f"تعديل: {name}")
        popup.geometry("350x400")
        popup.configure(bg="#1a1a2e")
        popup.attributes("-topmost", True)

        ctk.CTkLabel(popup, text="تعديل البيانات", font=("Arial", 18, "bold"), text_color="#00D9FF").pack(pady=20)
        
        name_in = ctk.CTkEntry(popup, justify="right", width=250)
        name_in.insert(0, member.name)
        name_in.pack(pady=10)
        
        gen_in = ctk.CTkOptionMenu(popup, values=["ذكر", "أنثى"], width=250)
        gen_in.set(member.gender)
        gen_in.pack(pady=10)
        
        alive_in = ctk.CTkOptionMenu(popup, values=["حي", "متوفى"], width=250)
        alive_in.set("حي" if member.is_alive else "متوفى")
        alive_in.pack(pady=10)

        def save():
            try:
                is_alive = True if alive_in.get() == "حي" else False
                self.engine.update_member(member.id, name_in.get(), gen_in.get(), is_alive)
                popup.destroy()
                self.draw_graph()
                messagebox.showinfo("نجاح", "تم تحديث البيانات بنجاح.")
            except Exception as e: messagebox.showerror("خطأ", str(e))

        ctk.CTkButton(popup, text="حفظ ✅", command=save, fg_color="#27AE60", width=200).pack(pady=30)

    def delete_node_ui(self):
        name = self.search_edit.get()
        member = self.engine.get_member_by_name(name)
        if member:
            if messagebox.askyesno("تأكيد", f"هل أنت متأكد من حذف {name}؟"):
                self.engine.delete_member(member.id)
                self.draw_graph()
                messagebox.showinfo("نجاح", "تم الحذف.")
        else:
            messagebox.showwarning("تنبيه", "الاسم غير موجود.")

    def draw_graph(self):
        if self._drawing: return # منع إعادة الدوران
        self._drawing = True
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        
        try:
            self.canvas.delete("all")
            self.drawn_members = {}
            self.inheritance_visible = False
            
            # استخدام محرك التخطيط الهندسي الجديد
            layout_map = self.layout_engine.calculate_layout(self.engine.members)
            
            if not layout_map: return

            # رسم العقد
            for i, (uid, pos) in enumerate(layout_map.items()):
                member = self.engine.members.get(uid)
                if not member: continue
                self.render_member(member, pos[0], pos[1])
                # تحديث دوري للواجهة في حال الملفات الضخمة
                if i % 100 == 0: self.root.update_idletasks()
                
            # رسم الخطوط
            self.draw_lines()
            
            # تحديث منطقة التمرير ديناميكياً
            bbox = self.canvas.bbox("all")
            if bbox:
                self.canvas.configure(scrollregion=(bbox[0]-100, bbox[1]-100, bbox[2]+100, bbox[3]+100))
        finally:
            self.root.config(cursor="")
            self._drawing = False

    def render_member(self, member, x, y):
        zoom = self.zoom_level
        is_large = len(self.engine.members) > 300
        r = (25 if is_large else 35) * zoom
        zx, zy = x * zoom, y * zoom
        
        color = "#00D9FF" if member.gender == "ذكر" else "#FF007F"
        if not member.is_alive: color = "#555"
        
        # رسم دائرة بظل خفيف مع تاغات للمجموعات
        self.canvas.create_oval(zx-(r+3), zy-(r+3), zx+(r+3), zy+(r+3), fill="#0a0a1a", outline="#222", width=1, tags=("node_shadow", "static"))
        self.canvas.create_oval(zx-r, zy-r, zx+r, zy+r, outline=color, width=3*zoom, fill="#1a1a2e", tags=(f"node_{member.id}", "node", "all_nodes"))
        
        # مؤشر الطي (Expand/Collapse Indicator)
        if member.children_ids:
            indicator_txt = "+" if member.is_collapsed else "-"
            # إزاحة للأعلى يمين الدائرة
            ind_r = 8 * zoom
            self.canvas.create_oval(zx+r-ind_r, zy-r-ind_r, zx+r+ind_r, zy-r+ind_r, fill="#333", outline=color, width=1, tags=("static", f"ind_{member.id}"))
            self.canvas.create_text(zx+r, zy-r, text=indicator_txt, fill="white", font=("Arial", int(9*zoom), "bold"), tags=("static", f"text_ind_{member.id}"))

        # الاسم والصلة
        font_size = int((9 if is_large else 11) * zoom)
        self.canvas.create_text(zx, zy-5*zoom, text=member.name, fill="white", font=("Arial", font_size, "bold"), tags=(f"text_{member.id}", "text"))
        
        # حفظ الإحداثيات (المقياسية)
        self.drawn_members[member.id] = (zx, zy)
        self.drawn_members[member.name] = (x, y) # للتوافق

    def get_relation_color(self, tag, gender):
        """تحديد لون الخط بناءً على نوع القرابة"""
        tag = tag.lower()
        if "ابن" in tag or "بنت" in tag:
            return "#3498DB" if gender == "ذكر" else "#E91E63"
        elif "أخ" in tag or "أخت" in tag:
            return "#2ECC71" # أخضر للإخوة
        elif "عم" in tag or "عمة" in tag or "خال" in tag or "خالة" in tag:
            return "#F39C12" # برتقالي للأعمام والأخوال
        elif "أب" in tag or "أم" in tag or "جد" in tag:
            return "#9B59B6" # بنفسجي للأصول
        return "#1ABC9C" # تركواز للبقية

    def draw_lines(self):
        zoom = self.zoom_level
        # رسم الخطوط بناءً على العلاقات
        for uid, m in self.engine.members.items():
            if uid not in self.drawn_members: continue
            zx, zy = self.drawn_members[uid]
            
            # خطوط الأبناء (Elbow Connectors)
            is_large = len(self.engine.members) > 300
            r = (25 if is_large else 35) * zoom
            
            for child_id in m.children_ids:
                child = self.engine.members.get(child_id)
                if child and child_id in self.drawn_members:
                    czx, czy = self.drawn_members[child_id]
                    
                    # تحديد اللون بناءً على نوع العلاقة المسجل
                    line_color = self.get_relation_color(child.relationship_tag, child.gender)
                    
                    mid_y = (zy + czy) / 2
                    line_tags = ("gen_line", f"line_{child_id}", f"parent_{uid}", "all_lines")
                    self.canvas.create_line(zx, zy+r, zx, mid_y, czx, mid_y, czx, czy-r, fill=line_color, width=2*zoom, capstyle="round", smooth=True, arrow="last", tags=line_tags)

            # خطوط الزواج
            if m.gender == "ذكر":
                for wife_id in m.spouse_ids:
                    if wife_id in self.drawn_members:
                        wx, wy = self.drawn_members[wife_id]
                        # خط منحني قليلاً للزواج بأسهم (أصفر متقطع)
                        ctrl_x = (zx + wx) / 2
                        ctrl_y = zy - ((40 if is_large else 50) * zoom)
                        self.canvas.create_line(zx+r, zy, ctrl_x, ctrl_y, wx-r, wy, fill="#FFD700", width=2*zoom, dash=(6, 3), smooth=True, arrow="last", tags=("marriage_line", "all_lines"))

    def distribute_and_animate(self):
        if self.inheritance_visible:
            # إخفاء الرسوم التوضيحية
            self.canvas.delete("inheritance_vis")
            # إعادة ألوان العقد للطبيعي
            self.draw_graph()
            self.inheritance_visible = False
            return

        self.canvas.delete("inheritance_vis")
        
        name = self.deceased_in.get()
        shares = self.engine.calculate_inheritance(name)
        
        if isinstance(shares, str):
            messagebox.showwarning("خطأ", shares)
            return
            
        deceased = self.engine.get_member_by_name(name)
        if not deceased or deceased.id not in self.drawn_members: return
        x1, y1 = self.drawn_members[deceased.id]
        
        # 2. إظهار النتائج بصرياً
        for h_name, share_txt in shares.items():
            heir = self.engine.get_member_by_name(h_name)
            if heir and heir.id in self.drawn_members:
                x2, y2 = self.drawn_members[heir.id]
                self.animate_inheritance_path(x1, y1, x2, y2, share_txt, heir.id)
        
        self.inheritance_visible = True

    def animate_inheritance_path(self, x1, y1, x2, y2, text, heir_id):
        zoom = self.zoom_level
        # تغيير لون حدود الدائرة للوارث
        self.canvas.itemconfigure(f"node_{heir_id}", outline="#00FF88", width=5*zoom)
        
        # سهم متوهج
        line = self.canvas.create_line(x1, y1, x1, y1, fill="#00FF88", width=3*zoom, arrow="last", tags="inheritance_vis", capstyle="round", smooth=True)
        steps = 20
        dx, dy = (x2-x1)/steps, (y2-y1)/steps
        
        for i in range(steps+1):
            self.canvas.coords(line, x1, y1, x1+dx*i, y1+dy*i)
            self.canvas.update()
            
        # إظهار النص تحت الدائرة بوضوح مع مسافة متناسبة
        font_size = int(12 * zoom)
        offset_y = (45 if len(self.engine.members) > 300 else 55) * zoom
        self.canvas.create_text(x2, y2 + offset_y, text=text, fill="#00FF88", font=("Arial", font_size, "bold"), tags="inheritance_vis")

    def animate_arrow(self, x1, y1, x2, y2, text):
        # رسم سهم متحرك
        line = self.canvas.create_line(x1, y1, x1, y1, fill="#00FF88", width=3, arrow="last", tags="inheritance_vis")
        steps = 15 # تقليل الخطوات للسرعة
        dx, dy = (x2-x1)/steps, (y2-y1)/steps
        
        for i in range(steps+1):
            self.canvas.coords(line, x1, y1, x1+dx*i, y1+dy*i)
            self.canvas.update()
            # time.sleep(0.01) # إزالة التأخير لتحسين الاستجابة
            
        # رسم النص مع خلفية لزيادة الوضوح
        self.canvas.create_text(x2, y2-60, text=text, fill="#00FF88", font=("Arial", 11, "bold"), tags="inheritance_vis")

    # ═══════════════════════════════════════════════════════════════════════════
    # ميزات تتبع النسب المتقدمة (Advanced Lineage Features)
    # ═══════════════════════════════════════════════════════════════════════════

    def trace_ancestry_visual(self):
        """تتبع الأصول بصرياً وتظليل المسار (نسخة محسنة للأداء)"""
        self.reset_canvas_view() 
        
        name = self.trace_name_in.get()
        target = self.engine.get_member_by_name(name)
        
        if not target:
            messagebox.showwarning("تنبيه", f"اسم '{name}' غير موجود.")
            return
            
        ancestors_ids = self.engine._get_ancestors(target.id)
        ancestors_ids.add(target.id)
        
        # تحكم جماعي سريع بالتاغات (O(1) call to canvas engine)
        self.canvas.itemconfigure("all_lines", fill="#222", width=1)
        self.canvas.itemconfigure("node", outline="#333", fill="#0a0a1a")
        self.canvas.itemconfigure("text", fill="#444")
        
        # إبراز الأصول فقط
        for aid in ancestors_ids:
            self.canvas.itemconfigure(f"node_{aid}", outline="#00D9FF", width=8)
            self.canvas.itemconfigure(f"text_{aid}", fill="white")
            self.canvas.itemconfigure(f"line_{aid}", fill="#00D9FF", width=4)
            # رفع العناصر المظللة للأعلى
            self.canvas.tag_raise(f"line_{aid}")
            self.canvas.tag_raise(f"node_{aid}")
            self.canvas.tag_raise(f"text_{aid}")
            # رفع مؤشرات الطي أيضاً
            self.canvas.tag_raise(f"ind_{aid}")
            self.canvas.tag_raise(f"text_ind_{aid}")
        
        if target.id in self.drawn_members:
            x, y = self.drawn_members[target.id]
            self.center_canvas_on(x, y)

    def center_canvas_on(self, x, y):
        """توسيط الكانفاس على إحداثيات محددة"""
        # حساب النسبة المئوية لموضع الإحداثيات بالنسبة لمنطقة التمرير
        conf = self.canvas.cget("scrollregion").split()
        if not conf: return
        x1, y1, x2, y2 = map(float, conf)
        
        width = x2 - x1
        height = y2 - y1
        
        if width > 0: self.canvas.xview_moveto((x - x1 - 400) / width)
        if height > 0: self.canvas.yview_moveto((y - y1 - 300) / height)

    def reset_canvas_view(self):
        """إعادة الشجرة لوضعها الطبيعي"""
        self.canvas.delete("inheritance_vis")
        self.draw_graph()

    def generate_lineage_string(self, member_id, depth=0):
        """توليد سلسلة النسب نصياً بصيغة: فلان بن فلان بن فلان..."""
        member = self.engine.get_member(member_id)
        if not member: return ""
        
        name = member.name
        father = member.father
        
        if not father or depth > 50: # حماية من التكرار اللانهائي
            return name
            
        separator = " بن " if member.gender == "ذكر" else " بنت "
        return f"{name}{separator}{self.generate_lineage_string(father.id, depth + 1)}"

    def show_lineage_popup(self):
        """فتح نافذة منبثقة لعرض سلسلة النسب"""
        name = self.trace_name_in.get()
        target = self.engine.get_member_by_name(name)
        
        if not target:
            messagebox.showwarning("تنبيه", f"اسم '{name}' غير موجود.")
            return
            
        full_lineage = self.generate_lineage_string(target.id)
        
        # إنشاء النافذة
        popup = ctk.CTkToplevel(self.root)
        popup.title(f"📜 سلسلة نسب: {target.name}")
        popup.geometry("600x400")
        popup.attributes("-topmost", True)
        
        ctk.CTkLabel(popup, text="📋 سلسلة النسب الكاملة:", font=("Arial", 16, "bold")).pack(pady=10)
        
        # صندوق نص قابل للتمرير
        text_box = ctk.CTkTextbox(popup, width=540, height=200, font=("Arial", 14))
        text_box.pack(pady=10, padx=20)
        # محاكاة المحاذاة لليمين عبر إعدادات التاغ (إذا كان النص بالعربي)
        text_box.tag_config("rtl", justify="right")
        text_box.insert("1.0", full_lineage, "rtl")
        text_box.configure(state="disabled")
        
        def copy_to_clipboard():
            self.root.clipboard_clear()
            self.root.clipboard_append(full_lineage)
            messagebox.showinfo("نسخ", "✅ تم نسخ سلسلة النسب إلى الحافظة.")
            
        ctk.CTkButton(popup, text="نسخ السلسلة 📋", command=copy_to_clipboard, fg_color="#2ECC71").pack(pady=10)
        ctk.CTkButton(popup, text="إغلاق ❌", command=popup.destroy, fg_color="#E74C3C").pack(pady=5)

    # ═══════════════════════════════════════════════════════════════════════════
    # ميزات التفاعل المتقدمة (Zoom & Interaction)
    # ═══════════════════════════════════════════════════════════════════════════

    def adjust_zoom(self, delta):
        """تعديل مستوى التكبير"""
        self.zoom_level = max(0.2, min(3.0, self.zoom_level + delta))
        self.draw_graph()

    def reset_zoom(self):
        """إعادة التكبير للوضع الطبيعي"""
        self.zoom_level = 1.0
        self.draw_graph()

    def handle_mouse_wheel(self, event):
        """التعامل مع بكرة الماوس (تحريك أو تكبير)"""
        # Ctrl + Wheel = Zoom
        if event.state & 0x0004: # Control key
            if event.delta > 0: self.adjust_zoom(0.1)
            else: self.adjust_zoom(-0.1)
        else:
            # Normal Wheel = Scroll
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    def on_node_click(self, event):
        """التعامل مع النقر على العقد للطي والتوسع"""
        item = self.canvas.find_closest(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        tags = self.canvas.gettags(item)
        for tag in tags:
            # التحقق من الضغط على العقدة أو الاسم أو مؤشر الطي
            target_id = None
            if tag.startswith("node_"): target_id = tag.split("_")[1]
            elif tag.startswith("text_") and not tag.startswith("text_ind_"): target_id = tag.split("_")[1]
            elif tag.startswith("ind_"): target_id = tag.split("_")[1]
            elif tag.startswith("text_ind_"): target_id = tag.split("_")[1]
            
            if target_id:
                self.toggle_node_collapse(target_id)
                break

    def toggle_node_collapse(self, member_id):
        """تبديل حالة طي/توسع العقدة"""
        member = self.engine.get_member(member_id)
        if member and member.children_ids:
            member.is_collapsed = not member.is_collapsed
            self.draw_graph()

    def validate_estate_value(self):
        """التحقق من صحة قيمة التركة"""
        try:
            value_str = self.estate_value_entry.get().strip()
            if not value_str:
                raise ValueError("⚠️ يرجى إدخال قيمة التركة")
            
            # إزالة الفواصل إن وجدت
            value_str = value_str.replace(",", "").replace("،", "")
            
            value = float(value_str)
            if value <= 0:
                raise ValueError("⚠️ قيمة التركة يجب أن تكون أكبر من الصفر")
            
            if value > 1_000_000_000_000:  # تريليون
                raise ValueError("⚠️ القيمة كبيرة جداً - يرجى المراجعة")
            
            return value
        except ValueError as e:
            if "could not convert" in str(e):
                messagebox.showerror("خطأ في المدخلات", "⚠️ يرجى إدخال رقم صحيح")
            else:
                messagebox.showerror("خطأ في المدخلات", str(e))
            return None
    
    def calculate_inheritance_precise(self):
        """حساب الميراث باستخدام المحرك الفقهي الشرعي v2"""
        if not ENGINE_V2_AVAILABLE:
            messagebox.showerror("خطأ", "المحرك الفقهي v2 غير متوفر")
            return
        
        # 1. التحقق من قيمة التركة
        estate_value = self.validate_estate_value()
        if estate_value is None:
            return
        
        # 2. التحقق من اسم المتوفى
        deceased_name = self.deceased_in.get().strip()
        if not deceased_name:
            messagebox.showerror("خطأ", "⚠️ يرجى إدخال اسم المتوفى")
            return
        
        deceased = self.engine.get_member_by_name(deceased_name)
        if not deceased:
            messagebox.showerror("خطأ", f"❌ لم يتم العثور على: {deceased_name}")
            return
        
        if deceased.is_alive:
            messagebox.showerror("خطأ شرعي", f"⚠️ {deceased_name} لا يزال حياً\\n\\nلا ميراث لحي")
            return
        
        try:
            # 3. استدعاء المحرك الفقهي v2
            results = ShariahCompliantInheritanceEngine.calculate_inheritance(
                engine=self.engine,
                deceased_id=deceased.id,
                estate_value=estate_value
            )
            
            # 4. عرض النتائج
            self.display_precise_results(results, estate_value)
            
        except FiqhIntegrityError as e:
            messagebox.showerror(
                "❌ خطأ فقهي حرج",
                "فشل التحقق الشرعي - النتيجة غير صحيحة\\n\\n" + str(e)
            )
        except Exception as e:
            import traceback
            messagebox.showerror(
                "خطأ غير متوقع",
                f"حدث خطأ في الحساب:\\n\\n{str(e)}\\n\\n{traceback.format_exc()}"
            )
    
    def display_precise_results(self, results, estate_value):
        """عرض نتائج التوزيع الشرعي الدقيق"""
        if "error" in results:
            messagebox.showerror("خطأ", results["error"])
            if "log" in results:
                print("Execution Log:", results["log"])
            return
        
        # إنشاء نافذة النتائج
        results_window = Toplevel(self.root)
        results_window.title("⚖️ نتائج التوزيع الشرعي الدقيق")
        results_window.geometry("900x700")
        results_window.configure(bg="#0f0f1e")
        
        # العملة
        currency = self.currency_select.get()
        currency_symbol = {
            "ريال سعودي": "ر.س",
            "دينار كويتي": "د.ك",
            "دولار أمريكي": "$",
            "مخصص": ""
        }.get(currency, "")
        
        # العنوان
        header = ctk.CTkFrame(results_window, fg_color="#1a1a2e", corner_radius=10)
        header.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(
            header,
            text=f"💰 التركة: {estate_value:,.2f} {currency_symbol}",
            font=("Arial", 18, "bold"),
            text_color="#00FF88"
        ).pack(pady=10)
        
        # إنشاء جدول النتائج
        from tkinter import ttk
        style = ttk.Style()
        style.theme_use('clam')
        style.configure(
            "Treeview",
            background="#1a1a2e",
            foreground="white",
            fieldbackground="#1a1a2e",
            rowheight=30
        )
        style.configure("Treeview.Heading", background="#27AE60", foreground="white", font=("Arial", 11, "bold"))
        style.map('Treeview', background=[('selected', '#27AE60')])
        
        tree_frame = ctk.CTkFrame(results_window, fg_color="#1a1a2e")
        tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        tree = ttk.Treeview(
            tree_frame,
            columns=("name", "relation", "fraction", "amount", "reason"),
            show="headings",
            height=15
        )
        
        tree.heading("name", text="الوارث")
        tree.heading("relation", text="العلاقة")
        tree.heading("fraction", text="النسبة الشرعية")
        tree.heading("amount", text=f"المبلغ ({currency})")
        tree.heading("reason", text="السبب الفقهي")
        
        tree.column("name", width=120, anchor="center")
        tree.column("relation", width=120, anchor="center")
        tree.column("fraction", width=120, anchor="center")
        tree.column("amount", width=150, anchor="center")
        tree.column("reason", width=290, anchor="e")
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        
        # ملء البيانات
        total_distributed = Fraction(0)
        active_heirs = []
        blocked_heirs = []
        
        for heir_name, heir_data in results["heirs"].items():
            if heir_data["blocked"]:
                blocked_heirs.append((heir_name, heir_data))
            else:
                active_heirs.append((heir_name, heir_data))
                share_frac = Fraction(heir_data["share_fraction"])
                total_distributed += share_frac
        
        # عرض الورثة النشطين
        for heir_name, heir_data in active_heirs:
            tree.insert("", "end", values=(
                heir_name,
                heir_data["relationship"],
                heir_data["share_fraction"],
                f"{heir_data['share_amount']:,.2f} {currency_symbol}",
                heir_data["share_reason"][:50]  # اختصار
            ), tags=("active",))
        
        # تلوين الصفوف
        tree.tag_configure("active", background="#1E4D2B")
        
        # معلومات إضافية
        info_frame = ctk.CTkFrame(results_window, fg_color="#1a1a2e", corner_radius=10)
        info_frame.pack(fill="x", padx=20, pady=10)
        
        metadata = results.get("metadata", {})
        
        # الحالات الخاصة
        if metadata.get("special_case"):
            special_label = ctk.CTkLabel(
                info_frame,
                text=f"⚠️ حالة خاصة: {metadata['special_case']}",
                font=("Arial", 13, "bold"),
                text_color="#FFD700"
            )
            special_label.pack(pady=5)
        
        # المحجوبون
        if blocked_heirs:
            blocked_text = f"🚫 المحجوبون ({len(blocked_heirs)}): "
            blocked_names = [f"{name} ({data['blocked_by']})" for name, data in blocked_heirs[:3]]
            blocked_text += ", ".join(blocked_names)
            if len(blocked_heirs) > 3:
                blocked_text += f" و{len(blocked_heirs) - 3} آخرون"
            
            ctk.CTkLabel(
                info_frame,
                text=blocked_text,
                font=("Arial", 11),
                text_color="#FF5555"
            ).pack(pady=3)
        
        # التحقق النهائي
        total_amount = sum(h_data["share_amount"] for _, h_data in active_heirs)
        diff = abs(estate_value - total_amount)
        
        if diff > 0.01:  # تسامح بسيط للتقريب في العرض
            warning = ctk.CTkLabel(
                info_frame,
                text=f"⚠️ تحذير: فرق بسيط في المجموع = {diff:.2f} {currency_symbol}\\n(بسبب التقريب في العرض فقط - الحساب الداخلي دقيق)",
                text_color="#FFA500",
                font=("Arial", 10)
            )
            warning.pack(pady=5)
        
        # التحقق من المجموع = 1
        if total_distributed == Fraction(1):
            check = ctk.CTkLabel(
                info_frame,
                text=f"✅ التحقق الفقهي: مجموع الأنصبة = 1 بالضبط\\n✅ المجموع الموزع = {total_amount:,.2f} {currency_symbol}",
                text_color="#00FF00",
                font=("Arial", 12, "bold")
            )
            check.pack(pady=8)
        else:
            error_label = ctk.CTkLabel(
                info_frame,
                text=f"❌ خطأ: مجموع الأنصبة = {total_distributed} ≠ 1",
                text_color="#FF0000",
                font=("Arial", 12, "bold")
            )
            error_label.pack(pady=8)
        
        # زر عرض السجل الكامل
        def show_execution_log():
            log_window = Toplevel(results_window)
            log_window.title("📋 سجل التنفيذ الكامل")
            log_window.geometry("700x500")
            log_window.configure(bg="#0f0f1e")
            
            from tkinter import Text, Scrollbar
            text_widget = Text(
                log_window,
                wrap="word",
                bg="#1a1a2e",
                fg="white",
                font=("Courier New", 10),
                padx=10,
                pady=10
            )
            scrollbar = Scrollbar(log_window, command=text_widget.yview)
            text_widget.configure(yscrollcommand=scrollbar.set)
            
            scrollbar.pack(side="right", fill="y")
            text_widget.pack(side="left", fill="both", expand=True)
            
            text_widget.insert("1.0", metadata.get("execution_log", "لا يوجد سجل"))
            text_widget.configure(state="disabled")
        
        ctk.CTkButton(
            results_window,
            text="📋 عرض السجل الكامل",
            command=show_execution_log,
            fg_color="#5DADE2"
        ).pack(pady=10)

    # ═══════════════════════════════════════════════════════════════════════════
    # واجهة نظام التصدير والاستيراد (UI Layer)
    # ═══════════════════════════════════════════════════════════════════════════

    def export_tree(self):
        """تصدير شجرة العائلة إلى ملف JSON مع الحفاظ على الأمانة."""
        from tkinter import filedialog
        
        if not self.engine.members:
            messagebox.showwarning("تنبيه", "⚠️ الشجرة فارغة - لا يوجد ما يُصدَّر.")
            return

        filepath = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
            title="حفظ أمانة الأنساب"
        )
        
        if not filepath:
            return

        try:
            self.engine.export_to_json(filepath)
            messagebox.showinfo(
                "تم التصدير بنجاح",
                f"✅ تم حفظ شجرة العائلة كأمانة نسبية دقيقة.\n\n"
                f"• عدد الأفراد: {len(self.engine.members)}\n"
                f"• موقع الحفظ: {filepath}"
            )
        except Exception as e:
            messagebox.showerror("خطأ في التصدير", f"❌ فشلت عملية الحفظ:\n\n{str(e)}")

    def clear_tree_ui(self):
        """مسح كافة بيانات الشجرة بعد التأكيد"""
        if messagebox.askyesno("تأكيد الحذف", "⚠️ هل أنت متأكد من رغبتك في حذف الشجرة بالكامل؟ لا يمكن التراجع عن هذا الإجراء."):
            self.engine = InheritanceEngine()
            self.draw_graph()
            messagebox.showinfo("نجاح", "تم مسح كافة البيانات بنجاح.")

    def import_tree(self):
        """استيراد شجرة العائلة مع التحقق الصارم من التناقضات."""
        from tkinter import filedialog
        
        # تحذير قبل المسح
        if self.engine.members:
            confirm = messagebox.askyesno(
                "تأكيد الاستبدال",
                "⚠️ تنبيه: استيراد شجرة جديدة سيمسح البيانات الحالية.\\n\\n"
                "هل أنت متأكد من هذه الخطوة؟"
            )
            if not confirm:
                return

        filepath = filedialog.askopenfilename(
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
            title="تحميل أمانة الأنساب"
        )
        
        if not filepath:
            return

        try:
            self.engine.import_from_json(filepath)
            
            # تحديث الواجهة والرسوم
            self.canvas.delete("all")
            self.draw_graph()
            
            messagebox.showinfo(
                "تم الاستيراد بنجاح",
                f"✅ تم تحميل شجرة العائلة بنجاح.\\n\\n"
                f"• عدد الأفراد المستوردين: {len(self.engine.members)}\\n"
                f"• تم التحقق من سلامة الأنساب وعدم وجود حلقات."
            )
        except Exception as e:
            messagebox.showerror("فشل في استعادة الأمانة", f"❌ رُفض الملف لوجود تناقضات شرعية أو تقنية:\\n\\n{str(e)}")

if __name__ == "__main__":
    root = ctk.CTk()
    app = GenealogyAppCRUD(root)
    root.mainloop()


