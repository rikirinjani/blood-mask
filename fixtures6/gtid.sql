SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ '11111111-2222-3333-4444-555555555555:1-5';
USE `synthetic`;
CREATE TABLE `t` (`email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES ('same@example.test');
