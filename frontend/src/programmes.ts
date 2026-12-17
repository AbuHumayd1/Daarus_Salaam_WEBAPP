export const programmes=[
['For true beginners','Beginner Arabic','Foundational Arabic Pathway','Build foundational vocabulary, reading fluency and correct pronunciation.','Live classes only'],
['Formal track','Arabic Programme','Ibtidā’iyyah → Iʿdādiyyah → Thānawiyyah','Study Nahwu, Sarf and Balaghah through a structured academic pathway.','Group or private teaching'],
['All levels','Qur’an Memorization & Revision','Hifz, Itqan & Muraja’ah','Structured memorization, Tajweed and revision with individual guidance.','Group or private teaching'],
['Islamic sciences','Islamic Studies','Foundational studies and classical Arabic texts','Study Aqeedah, Fiqh, Tafseer, Hadith and Seerah. The classical texts track follows the traditional academic stages.','Group or private teaching']];

// Publish only approved public media. Video URLs must point to browser-playable media.
export type ProgrammeResources={videoUrl?:string;posterUrl?:string;captionsUrl?:string;syllabusUrl?:string;duration?:string};
export const programmeResources:Record<string,ProgrammeResources>={
 'beginner-arabic':{},
 'arabic':{},
 'quran':{},
 'islamic-studies':{}
};

export const slugs=['beginner-arabic','arabic','quran','islamic-studies'];
export const programmeTopics=[['Foundational vocabulary','Reading fluency','Pronunciation'],['Nahwu','Sarf','Balaghah'],['Memorization','Tajweed','Revision'],['Aqeedah','Fiqh','Tafseer','Hadith','Seerah']];
